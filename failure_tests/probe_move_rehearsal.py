"""Exercise the restored bridge's complete scan in dort/if 197e953.

All records, deployments and effects are synthetic. Success reproduces
specific gaps in stage A. No node, signing or HTTP client is used.
"""
import argparse
import base64
from contextlib import closing, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock

from probe_held_restart import modules
from probe_review import complete_scan, fake_deploy


def compare(checkout, root):
    records, bridge = modules(checkout)
    records.connect = lambda _: Mock()
    records.sign_record = lambda client, key, record: fake_deploy(record)
    records.deploy_from_bytes = lambda data: fake_deploy(json.loads(data))
    records.wait_finalized = lambda *args: "block"
    placeholder = root / "placeholder"
    placeholder.write_text("synthetic")
    posts = []

    def start(directory):
        args = SimpleNamespace(state_dir=directory, signing_key_file=placeholder, iter_public_key="iter",
                               owner_public_key="owner", provider_url=None, provider_key_file=None,
                               send_attempt_headers=False, node_grpc_address=None, start_height=1)
        worker = bridge.Bridge(args)

        def accept(path, digest, writer, session, attempt, body):
            posts.append((writer, session, attempt, body))
            call = dict(json.loads(path.read_text()), state="answered", status=200,
                        response=base64.b64encode(b"saved").decode())
            path.write_text(json.dumps(call))
            return call

        worker.call_provider = accept
        return worker

    request = records.request_record("fixture", 1, b"{}")
    first = ("01", "iter", request)
    alias = ("02", "iter", request)
    fresh = ("03", "iter", records.request_record("fixture", 2, b"{}"))
    answered = ("04", "bridge", records.response_record("01", "fixture", 1, "answered", 200, b"saved"))
    unknown = ("05", "bridge", records.response_record("01", "fixture", 1, "unknown"))
    owner = ("06", "owner", records.supersede_record("01", "owner"))
    proposal = ("07", "iter", records.supersede_record("01", "blocked-user-task"))
    refusal = ("08", "bridge", records.release_record("01", "07", "refused", "one-per-step"))

    # Cut before exclusive creation, then on either side of the simulated
    # provider acceptance. Neither the scan nor the old copy sees that effect.
    original = root / "original"
    worker = start(original)
    with closing(worker.lock):
        # Model an earlier automatic release. Even the stale copy knows
        # the allowance was spent. Only the later hold will be missing.
        worker.allowance.update(sequence=2, released=2)
        (original / "allowance.json").write_text(json.dumps(worker.allowance))
        before = "before"
        copytree(original, root / before)
        accept = worker.call_provider

        def interrupt(path, *args):
            copytree(original, root / "sent")
            saved = accept(path, *args)
            copytree(original, root / "answered")
            raise InterruptedError("stop before publishing the answer")

        worker.call_provider = interrupt
        worker.chain = complete_scan(first)
        try:
            worker.serve_new_records()
        except InterruptedError:
            pass
        else:
            raise AssertionError("missing interruption")
    assert posts == [("01", "fixture", 1, b"{}")]
    attempts = {"01": 1, "02": 1, "03": 2}

    def replay(name, snapshot, *rows, held=False):
        directory = copytree(root / snapshot, root / name)
        if held:
            (directory / "unresolved.json").write_text('["01"]')
        restored = start(directory)
        with closing(restored.lock):
            assert restored.allowance["step_ended"] < restored.allowance["released"]
            restored.chain = complete_scan(*rows)
            offset = len(posts)
            restored.serve_new_records()
            calls = [row[0] for row in posts[offset:]]
            assert posts[offset:] == [(writer, "fixture", attempts[writer], b"{}") for writer in calls]
            return calls, restored

    assert replay("stale", before, first)[0] == ["01"]
    assert posts[0] == posts[1]
    for snapshot, outcome in (("sent", "unknown"), ("answered", "answered")):
        calls, restored = replay("recover-" + snapshot, snapshot, first)
        reply = json.loads((restored.state / "replies/01").read_bytes())
        assert calls == [] and reply == (answered[2] if outcome == "answered" else unknown[2])
        assert restored.unresolved == ({"01"} if snapshot == "sent" else set())

    assert replay("same-id", before, first, answered)[0] == []
    assert replay("closed", before, first, owner)[0] == []
    assert replay("new-id", before, first, answered, alias)[0] == ["02"]
    assert posts[-1][1:] == posts[0][1:]
    assert replay("saved", "answered", first, answered, alias)[0] == []

    assert replay("unknown", before, first, unknown, fresh)[0] == ["03"]
    assert replay("held", before, first, unknown, fresh, held=True)[0] == []
    assert replay("released", before, first, unknown, owner, fresh, held=True)[0] == ["03"]
    # Rehearsal table at 197e953. Keep 01 visible and insert 02
    # after any response or supersede, before the fresh attempt 03.
    for index, (snapshot, seen, following, held, expected) in enumerate((
        (before, (), (), False, ["01"]),
        ("sent", (), (), False, []),
        ("answered", (), (), False, []),
        (before, (answered,), (), False, ["02"]),
        (before, (owner,), (), False, ["02"]),
        (before, (unknown,), (fresh,), False, ["02", "03"]),
        (before, (unknown,), (fresh,), True, []),
    )):
        calls, restored = replay(f"alias-{index}", snapshot,
                                 first, *seen, alias, *following, held=held)
        assert calls == expected
        if snapshot in ("sent", "answered"):
            reply = json.loads((restored.state / "replies/01").read_bytes())
            second = restored.state / "replies/02"
            if snapshot == "sent":
                assert reply == unknown[2] and "02" in restored.held and not second.exists()
            else:
                assert reply == answered[2] and json.loads(second.read_bytes()) == dict(answered[2], request="02")

    for held in (False, True):
        calls, restored = replay(f"refused-{held}", before, first, unknown, proposal, refusal, fresh, held=held)
        decision = restored.allowance["decisions"]["07"]
        assert (decision["decision"], decision["rule"], calls) == (
            ("refused", "one-per-step", []) if held else ("honoured", "not-held", ["03"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--if-checkout", type=Path, default=Path(__file__).resolve().parents[2] / "if")
    checkout = parser.parse_args().if_checkout.resolve()
    with TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
        compare(checkout, Path(tmp))
    print("Pre-claim copy repeated 01. Sent and answered copies made no new call.")
    print("Final response closed 01 but a second ID for that attempt repeated it without the claim.")
    print("Stale copy lost the hold and changed a settled refusal to honoured/not-held.")
    print("Second ID after an owner closure reached the provider. The retained hold blocked both later IDs.")
