"""Reproduce an owner supersede hidden after a clean bridge start.

Use the reference reader, bridge and call journal. Replace the node, keys,
provider and response publication. Verify the observed counterexample and
controls, without touching an existing state directory.
"""
import argparse
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as Row
from unittest.mock import Mock, patch

from probe_held_restart import modules


class Unavailable(Exception):
    pass


class Incomplete(Exception):
    pass


def trial(checkout, root, gap, mode):
    records, bridge = modules(checkout)
    records.F1r3flyClientException = Unavailable
    node = Mock()
    records.connect = lambda _: node
    key = root / "placeholder"
    key.write_text("synthetic")
    args = Row(state_dir=root, signing_key_file=key, iter_public_key="iter", owner_public_key="owner",
               provider_url=None, provider_key_file=None, send_attempt_headers=False,
               node_grpc_address=None, start_height=1)
    rows = {"R": records.request_record("session", 1, b"{}"),
            "C": records.supersede_record("R", "owner"),
            "S": records.request_record("session", 2, b"{}")}
    blocks = {}
    locations = {}

    def add(height, parents, deploy=None):
        name = f"{len(blocks) + 1:064x}"
        info = Row(blockNumber=height, blockHash=name, parentsHashList=parents)
        blocks[name] = Row(blockInfo=info, deploys=[])
        if deploy:
            locations[deploy] = name
            signer = "owner" if deploy == "C" else "iter"
            blocks[name].deploys.append(Row(sig=deploy, deployer=signer, errored=False))
        return name

    start = add(1, [])
    request = add(2, [start], "R")
    closure = add(3, [request], "C")
    sibling = add(3, [request])
    tip = add(4, [closure, sibling], "S")

    def show(name):
        if gap == "parent" and name == closure:
            raise Unavailable()
        return blocks[name]

    def status(deploy):
        pending = gap == "status" and deploy == "C"
        return Row(state=records.DEPLOY_STATE_PENDING if pending else records.DEPLOY_STATE_FINALIZED,
                   latestBlockHash=bytes.fromhex(locations[deploy]))

    node.show_block.side_effect = show
    node.deploy_finalization_status.side_effect = status
    records.read_record = lambda client, deploy, name: None if gap == "data" and deploy == "C" else rows[deploy]
    records.sign_record = lambda client, key, record: Row(
        sig=record["request"].encode(), SerializeToString=lambda: b"synthetic")
    records.wait_finalized = Mock()
    instance = bridge.Bridge(args)
    calls = []

    def provider(call_file, digest, deploy, session, attempt, body):
        calls.append(deploy)
        call = json.loads(call_file.read_text())
        call.update(state="answered", status=200, response="e30=")
        call_file.write_text(json.dumps(call))
        return call

    instance.call_provider = provider

    def step():
        chain = instance.chain
        poll = chain.poll
        delivered = []

        def observe():
            found = poll()
            delivered.extend(d for d, _, _ in found)
            # The synthetic tip stays at 4. This tests two possible caller
            # behaviours on this trace only, not a general completeness API.
            if chain.next_height < 5:
                if mode == "drop":
                    return []
                if mode == "rescan":
                    raise Incomplete()
            return found

        with patch.object(chain, "poll", observe):
            try:
                instance.serve_new_records()
            except Incomplete:
                instance.chain = instance.reader_from_saved_height()
        return "".join(delivered), chain.unserved_blocks, chain.next_height, "".join(calls)

    try:
        node.last_finalized_block.return_value = blocks[start]
        instance.serve_new_records()
        if int((root / "next_height").read_text()) != 2 or calls:
            raise AssertionError("expected a clean first poll")
        if mode == "claimed":
            instance.response_for("R", rows["R"])
            calls.clear()
        node.last_finalized_block.return_value = blocks[tip]
        first, repeated = step(), step()
        gap = None
        return first, repeated, step()
    finally:
        instance.lock.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--if-checkout", type=Path, default=Path(__file__).resolve().parents[2] / "if")
    checkout = parser.parse_args().if_checkout
    full = ("RCS", 0, 5, "S")
    quiet = ("", 0, 5, "S")
    print("Each poll shows (reader rows, unserved blocks, next height, cumulative new provider entries)")
    for gap, mode in [("none", "reference"), ("parent", "reference"), ("status", "reference"),
                      ("data", "reference"), ("parent", "claimed"), ("parent", "drop"),
                      ("parent", "rescan"), ("status", "rescan"), ("data", "rescan")]:
        with TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
            result = trial(checkout, Path(tmp), gap, mode)
        missing, floor = (1, 2) if gap == "parent" else (0, 3)
        calls = {"reference": "RS", "claimed": "S", "drop": "", "rescan": ""}[mode]
        first = ("RS", missing, floor, calls)
        repeat = ("", missing, floor, calls)
        restored = ("C", 0, 5, calls)
        expected = (full, quiet, quiet) if gap == "none" else (first, repeat, restored)
        if mode == "rescan":
            expected = first, first, full
        print(gap, mode, result)
        if result != expected:
            raise AssertionError(f"trace changed, expected {expected}")


if __name__ == "__main__":
    main()
