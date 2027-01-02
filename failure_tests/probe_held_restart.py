"""Offline review of whether a held request survives an arbitrarily long wait.

Uses the sibling if checkout's actual bridge and finalized-record reader.
Replace the network, signing key, node data and effect with test doubles.
"""
import argparse
from contextlib import contextmanager, redirect_stdout
from importlib.util import module_from_spec, spec_from_file_location
from io import StringIO
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch


def load(name, path):
    spec = spec_from_file_location(name, path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@contextmanager
def reference_package(checkout, records):
    """Expose the selected checkout's records and optional identity rule to offline probes."""
    package = SimpleNamespace(records=records)
    with patch.dict(sys.modules, {"chain_llm": package, "chain_llm.records": records}):
        # Never borrow an identity rule from a previously imported checkout.
        sys.modules.pop("chain_llm.identity", None)
        path = checkout / "chain_llm/identity.py"
        if path.is_file():
            package.identity = load("chain_llm.identity", path)
            sys.modules["chain_llm.identity"] = package.identity
        yield package


def modules(checkout):
    # Stub imports used by signing and networking. Keep the actual scan,
    # checkpoint, lock, request validation and hold logic.
    stubs = {name: Mock() for name in (
        "grpc", "f1r3fly.client", "f1r3fly.crypto", "f1r3fly.par", "f1r3fly.util",
        "f1r3fly.pb.CasperMessage_pb2", "f1r3fly.pb.DeployServiceCommon_pb2")}
    with patch.dict(sys.modules, stubs):
        records = load("records", checkout / "chain_llm/records.py")
        with reference_package(checkout, records):
            bridge = load("bridge", checkout / "chain_llm/bridge.py")
    # The fake clients supply already decoded values in data.par. Exercise
    # the reader's own distinction between no data, a non-record and a map.
    records.par_value = lambda value: value
    bridge.PrivateKey.from_hex.return_value.get_public_key.return_value.to_hex.return_value = "bridge"
    return records, bridge


def trial(records, bridge, root, gap, restart=True, pin=False):
    # A is unresolved before this experiment. B appears at height 10.
    root.joinpath("unresolved.json").write_text('["A"]')
    key = root / "placeholder"
    key.write_text("synthetic")
    args = SimpleNamespace(state_dir=root, signing_key_file=key, iter_public_key="iter", owner_public_key="owner",
                           provider_url=None, provider_key_file=None, send_attempt_headers=False,
                           node_grpc_address=None, start_height=1)
    node = Mock()
    records.connect = lambda _: node
    tip = 10
    blocks = {10: ("B", records.request_record("session", 2, b"{}"))}

    def block_hash(h):
        return f"{h:064x}"

    # The reference reader follows parent links from the last finalized block (dort/if, after the missed
    # sibling block of 2026-12-26). Here each height holds one block whose parent is the height below.
    def block(h):
        return SimpleNamespace(
            blockInfo=SimpleNamespace(blockNumber=h, blockHash=block_hash(h),
                                      parentsHashList=[block_hash(h - 1)] if h > 1 else []),
            deploys=[SimpleNamespace(sig=blocks[h][0], deployer="owner" if blocks[h][0] == "S" else "iter",
                                     errored=False, term=records.record_term(blocks[h][1]))] if h in blocks else [])

    node.show_blocks.side_effect = lambda _: [SimpleNamespace(blockNumber=tip)]
    node.last_finalized_block.side_effect = lambda: block(tip)
    node.show_block.side_effect = lambda key: block(int(key, 16))
    node.deploy_finalization_status.side_effect = lambda key: SimpleNamespace(
        state=records.DEPLOY_STATE_FINALIZED,
        latestBlockHash=bytes.fromhex(next(block_hash(h) for h, (d, _) in blocks.items() if d == key)))
    node.get_data_at_deploy_id.side_effect = lambda deploy, block_hash: SimpleNamespace(
        par=[blocks[int(block_hash, 16)][1]])
    dispatched = []

    def start():
        instance = bridge.Bridge(args)
        instance.answer = lambda key, request: dispatched.append(key)
        return instance

    instance = start()
    try:
        instance.serve_new_records()
        if "B" not in instance.requests or dispatched:
            raise AssertionError("B was not observed and held")
        tip += gap
        instance.serve_new_records()
        if restart:
            instance.lock.close()
            if pin:
                # Positive control only. Emulate a durable cursor pinned to B
                # inside the temporary fixture. No change to the real bridge.
                (root / "next_height").write_text("10")
            instance = start()
        scan = instance.chain.next_height
        instance.serve_new_records()
        if dispatched or "A" not in instance.unresolved:
            raise AssertionError("hold released without supersede")
        tip += 1
        blocks[tip] = ("S", records.supersede_record("A", "owner"))
        instance.serve_new_records()
        if "A" in instance.unresolved:
            raise AssertionError("supersede not processed")
        return scan, dispatched
    finally:
        instance.lock.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--if-checkout", type=Path, default=Path(__file__).resolve().parents[2] / "if")
    args = parser.parse_args()
    records, bridge = modules(args.if_checkout)
    overlap = bridge.RESCAN_OVERLAP_BLOCKS
    failures = 0
    for gap, restart, pin in ((3*overlap, False, False), (overlap-1, True, False),
                              (overlap, True, False), (3*overlap, True, False),
                              (3*overlap, True, True)):
        with TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
            scan, dispatched = trial(records, bridge, Path(tmp), gap, restart, pin)
        ok = dispatched == ["B"]
        failures += int(not ok)
        print(f"{'PASS' if ok else 'FAIL'} gap={gap}, restart={restart}, pin={pin}, next scan={scan}, "
              f"dispatches after supersede={dispatched}")
    return int(bool(failures))


if __name__ == "__main__":
    sys.exit(main())
