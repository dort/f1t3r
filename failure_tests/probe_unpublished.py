"""Check the proposed one-unpublished-attempt bound against dort/if 01e8669.

Use the reference bridge's complete polls, saved calls and supersede logic.
All records, provider arrivals, signing and finalization are synthetic.
The two optional guards below are comparisons only. Neither is in the bridge.
"""
import argparse
from contextlib import closing, redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock

from probe_held_restart import modules
from probe_review import complete_scan, fake_deploy


class StopPoll(Exception):
    pass


def compare(checkout, root):
    records, bridge = modules(checkout)
    bridge.DeployAdmissionRefused = type("Refused", (Exception,), {})
    records.connect = lambda _: Mock()
    records.sign_record = lambda client, key, record: fake_deploy(record)
    records.deploy_from_bytes = lambda data: fake_deploy(json.loads(data))
    key = root / "placeholder"
    key.write_text("synthetic")
    aa, bb = [(name, "iter", records.request_record("fixture", number, b"{}"))
              for number, name in enumerate(("aa", "bb"), 1)]
    closed = ("cc", "owner", records.supersede_record("aa", "owner"))
    published = ("dd", "bridge", records.response_record("aa", "fixture", 1, "answered", 200, b"{}"))

    expected = {"aa": 1, "bb": 2, "ee": 1, "ff": 2}

    def poll(name, rows, *, stop=True, blocked=False, failure=RuntimeError):
        args = SimpleNamespace(state_dir=root / name, signing_key_file=key, iter_public_key="iter",
                               owner_public_key="owner", provider_url=None, provider_key_file=None,
                               send_attempt_headers=False, node_grpc_address=None, start_height=1)
        worker = bridge.Bridge(args)
        worker.chain = complete_scan(*rows)
        calls, replies = [], []

        def accept(path, digest, writer, session, attempt, body):
            calls.append((writer, session, attempt, body))
            call = dict(json.loads(path.read_text()), state="answered", status=200, response="e30=")
            path.write_text(json.dumps(call))
            if failure is StopPoll:
                raise StopPoll  # arrival saved, no reply signed yet
            return call

        def finalize(*args):
            if failure:
                raise failure("synthetic non-finalization")

        answer = worker.answer

        def guarded(writer, request):
            # Simulate an outstanding publication barrier on fresh calls only.
            path = worker.state / "calls" / f"{request['session']}.{request['attempt']}.json"
            if blocked and not path.exists():
                return
            answer(writer, request)
            if stop and writer not in worker.answered:
                raise StopPoll

        records.wait_finalized = finalize
        worker.client.send_deploy.side_effect = lambda deploy: replies.append(json.loads(deploy.SerializeToString()))
        worker.call_provider = accept
        worker.answer = guarded
        with closing(worker.lock):
            try:
                worker.serve_new_records()
            except (StopPoll, TimeoutError):
                pass
        assert calls == [(writer, "fixture", expected[writer], b"{}") for writer, *_ in calls]
        for reply in replies:
            writer = reply["request"]
            assert reply == records.response_record(writer, "fixture", expected[writer],
                                                    "answered", 200, b"{}")
        return [c[0] for c in calls], [r["request"] for r in replies], worker.answered

    both = [aa, bb]
    # Current loop and an unrecognised restore to before either claim.
    for directory in ("original", "stale"):
        assert poll(directory, both, stop=False) == (["aa", "bb"], ["aa", "bb"], set())
    assert poll("serial", both) == (["aa"], ["aa"], set())
    assert poll("serial", both, failure=None) == (["bb"], ["aa", "bb"], {"aa", "bb"})
    assert poll("late", both, failure=TimeoutError) == (["aa"], ["aa"], set())
    assert poll("late", [aa, published, bb], failure=None) == (["bb"], ["bb"], {"aa", "bb"})

    for failure in (RuntimeError, TimeoutError, StopPoll):
        name = failure.__name__
        replies = [] if failure is StopPoll else ["aa"]
        assert poll(name, [aa], failure=failure) == (["aa"], replies, set())
        # The supersede closes aa even though no response was published.
        # A strict barrier prevents bb but the normal queue never retries aa.
        for _ in range(2):
            assert poll(name, [aa, closed, bb], blocked=True, failure=None) == ([], [], {"aa"})
        assert poll(name, [aa, closed, bb]) == (["bb"], ["bb"], {"aa"})
        assert len(list((root / name / "calls").glob("*.json"))) == 2

    # Compare an unrecognised restore that lacks the earlier claim.
    assert poll("before", [aa, closed, bb]) == (["bb"], ["bb"], {"aa"})
    # Even a barrier derived from every surviving claim knows nothing about
    # the two arrivals if a second restore loses bb as well. A later alias
    # still names the original attempt. Compare a copy that retained both.
    rows = [aa, closed, bb, ("cd", "owner", records.supersede_record("bb", "owner")),
            ("ee", "iter", aa[2]), ("ff", "iter", bb[2])]
    assert poll("RuntimeError", rows, blocked=True, failure=None) == ([], ["ee", "ff"], set(expected))
    assert poll("lost", rows) == (["ee"], ["ee"], {"aa", "bb"})
    assert poll("lost", rows, failure=None) == (["ff"], ["ee", "ff"], set(expected))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--if-checkout", type=Path, default=Path(__file__).resolve().parents[2] / "if")
    with TemporaryDirectory() as tmp, redirect_stdout(StringIO()), redirect_stderr(StringIO()):
        compare(parser.parse_args().if_checkout.resolve(), Path(tmp))
    print("Current loop and stale copy each called aa and bb. Serial retry reused aa.")
    print("After owner closure, stopping the failed poll left two unpublished calls across restarts.")
    print("A strict barrier blocked bb twice even with finalization available. No reply was retried.")
    print("Two lost claims allowed repeats under ee and ff. With both claims, neither repeated.")
