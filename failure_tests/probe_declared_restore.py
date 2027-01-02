"""Review option B in dort/if 07e9748 with the reference reader and bridge.

The backup predates the only paid call. There is only one writer at a
time. The restore boundary and retained no-call record are simulated,
as are the blocks, finalization, signing and provider.
"""
import argparse
from contextlib import closing, redirect_stdout
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as Row
from unittest.mock import Mock

from probe_held_restart import modules
from probe_review import fake_deploy


def compare(checkout, root):
    records, bridge = modules(checkout)
    bridge.DeployAdmissionRefused = type("Refused", (Exception,), {})
    records.sign_record = lambda client, key, record: fake_deploy(record)
    records.wait_finalized = lambda *args: None
    placeholder = root / "placeholder"
    placeholder.write_text("synthetic")
    request = records.request_record("fixture", 2, b"{}")
    prefix = [
        ("aa", "iter", records.request_record("fixture", 1, b"{}")),
        ("cc", "owner", records.supersede_record("aa", "owner")),
        ("bb", "iter", request),
    ]
    calls, publications = [], []

    def start(name, rows):
        node = Mock()
        records.connect = lambda _: node
        blocks, locations, data = {}, {}, {}
        for h, (sig, signer, row) in enumerate(rows, 1):
            key = f"{h:02x}"
            locations[sig], data[sig] = key, row
            info = Row(blockNumber=h, blockHash=key, parentsHashList=[f"{h-1:02x}"] if h > 1 else [])
            deploy = Row(sig=sig, deployer=signer, errored=False, term=records.record_term(row))
            blocks[key] = Row(blockInfo=info, deploys=[deploy])
        node.last_finalized_block.return_value = blocks[key]
        node.show_block.side_effect = blocks.__getitem__
        node.deploy_finalization_status.side_effect = lambda sig: Row(
            state=records.DEPLOY_STATE_FINALIZED, latestBlockHash=bytes.fromhex(locations[sig]))
        node.get_data_at_deploy_id.side_effect = lambda sig, block_hash: Row(par=[data[sig]])
        node.send_deploy.side_effect = lambda deploy: publications.append(json.loads(deploy.SerializeToString()))
        worker = bridge.Bridge(Row(state_dir=root / name, signing_key_file=placeholder, iter_public_key="iter",
                                   owner_public_key="owner", provider_url=None, provider_key_file=None,
                                   send_attempt_headers=False, node_grpc_address=None, start_height=1))

        def accept(path, digest, writer, session, attempt, body):
            calls.append((writer, session, attempt, body))
            call = dict(json.loads(path.read_text()), state="answered", status=200, response="e30=")
            path.write_text(json.dumps(call))
            return call

        worker.call_provider = accept
        return worker

    def timeout(*args):
        raise TimeoutError("submitted, no verdict yet")

    records.wait_finalized = timeout
    old = start("old", prefix)
    with closing(old.lock):
        try:
            old.serve_new_records()
        except TimeoutError:
            pass
        else:
            raise AssertionError("expected ambiguous publication")
    records.wait_finalized = lambda *args: None
    answer, = publications
    assert answer == records.response_record("bb", "fixture", 2, "answered", 200, b"{}")
    assert calls == [("bb", "fixture", 2, b"{}")]

    # A declared restore through height 2 sees aa already closed. Even
    # recording every visible attempt cannot cover bb at height 3.
    def restore(name, through):
        worker = start(name, prefix[:through])
        with closing(worker.lock):
            found = worker.chain.poll()
            assert worker.chain.complete and found == prefix[:through]
            assert worker.highest_block.height == through
            for sig, signer, row in found:
                if signer != "iter":
                    continue
                path = worker.state / "calls" / f"fixture.{row['attempt']}.json"
                path.write_text(json.dumps(dict(state="unknown", request_deploy_id=sig,
                                                request_sha256=sha256(b"{}").hexdigest())))

    restore("behind", 2)
    caught_up = start("behind", prefix)
    with closing(caught_up.lock):
        caught_up.serve_new_records()
        assert caught_up.chain.complete and calls == [calls[0]] * 2

    # Control with a boundary covering the old writer. No repeat.
    # Publishing an ordinary unknown still competes with the old reply.
    restore("covered", 3)
    recovered = start("covered", prefix)
    with closing(recovered.lock):
        recovered.serve_new_records()
        assert recovered.unresolved == {"bb"} and len(calls) == 2
    hold = publications[-1]
    assert hold == records.response_record("bb", "fixture", 2, "unknown")
    held = [*prefix, ("dd", "bridge", hold)]
    reader = start("both", [*held, ("ee", "bridge", answer)])
    with closing(reader.lock):
        seen = reader.chain.poll()
        assert reader.chain.complete and [r["outcome"] for _, s, r in seen if s == "bridge"] == ["unknown", "answered"]

    # Separate continuation, before any late reply. Is a normal hold
    # restricted to an owner decision? Is the attempt still spent after it?
    proposal = ("ff", "iter", records.supersede_record("bb", "retry"))
    resumed = start("covered", [*held, proposal, ("ab", "iter", request)])
    with closing(resumed.lock):
        resumed.serve_new_records()
        assert publications[-2] == records.release_record("bb", "ff", "honoured", "within-bounds")
        assert publications[-1] == dict(hold, request="ab")
        assert resumed.unresolved == {"ab"} and len(calls) == 2


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--if-checkout", type=Path, default=Path(__file__).resolve().parents[2] / "if")
    with TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
        compare(parser.parse_args().if_checkout.resolve(), Path(tmp))
    print("Complete through 2 missed the paid request at 3. Catch-up repeated it.")
    print("Covering 3 prevented the repeat. The reader returned both unknown and the late answer.")
    print("An ordinary hold admitted automatic release. The retained attempt stopped a later alias.")
