"""Read a long synthetic chain, restart, and temporarily report an older finalized tip.

Use the sibling reader and bridge with fake blocks, an owner supersede and a
recorder in place of answer. Nothing is sent to a node or a provider.
"""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as Row
from unittest.mock import Mock

from probe_held_restart import modules


def trial(checkout, root, height, restart, lag, first):
    records, bridge = modules(checkout)
    key = root / "placeholder"
    key.write_text("synthetic")
    args = Row(state_dir=root, signing_key_file=key, iter_public_key="iter", owner_public_key="owner",
               provider_url=None, provider_key_file=None, send_attempt_headers=False,
               node_grpc_address=None, start_height=1)
    node = Mock()
    records.connect = lambda _: node
    tip = height
    history = {first: ("A", "iter", records.request_record("session", 1, b"{}")),
               first + 1: ("S", "owner", records.supersede_record("A", "owner")),
               height + 1: ("B", "iter", records.request_record("session", 2, b"{}"))}
    heights = {item[0]: h for h, item in history.items()}

    def block(h):
        info = Row(blockNumber=h, blockHash=f"{h:064x}", parentsHashList=[f"{h-1:064x}"] if h > 1 else [])
        deploys = []
        if h in history:
            sig, signer, record = history[h]
            deploys.append(Row(sig=sig, deployer=signer, errored=False, term=records.record_term(record)))
        return Row(blockInfo=info, deploys=deploys)

    node.last_finalized_block.side_effect = lambda: block(tip)
    node.show_block.side_effect = lambda key: block(int(key, 16))
    node.deploy_finalization_status.side_effect = lambda sig: Row(
        state=records.DEPLOY_STATE_FINALIZED, latestBlockHash=bytes.fromhex(f"{heights[sig]:064x}"))
    node.get_data_at_deploy_id.side_effect = lambda sig, block_hash: Row(par=[history[int(block_hash, 16)][2]])
    requested = []

    def start():
        b = bridge.Bridge(args)

        def record(sig, request):
            requested.append(sig)
            b.answered.add(sig)
        b.answer = record
        return b

    b = start()
    try:
        b.serve_new_records()
        saved = int((root / "next_height").read_text())
        assert saved == height + 1 and "A" in b.answered and not requested
        if restart:
            b.lock.close()
            b = start()
        floor = b.chain.from_height
        if lag:
            tip = lag
            b.serve_new_records()
        after = int((root / "next_height").read_text())
        tip = height + 1
        b.serve_new_records()
        return floor, after, requested, int((root / "next_height").read_text())
    finally:
        b.lock.close()


def at_floor(checkout, tip):
    """A block at the inclusive floor can be the tip or an ancestor."""
    records, _ = modules(checkout)
    floor = 71
    visited = []

    def block(height):
        visited.append(height)
        info = Row(blockNumber=height, blockHash=str(height), parentsHashList=[str(height-1)])
        return Row(blockInfo=info, deploys=[])

    node = Row(last_finalized_block=lambda: block(tip), show_block=lambda key: block(int(key)))
    reader = records.FinalizedRecords(node, [], floor)
    reader.poll()
    return (visited == list(range(tip, floor-1, -1)) and reader.newest_height == tip
            and reader.next_height == tip + 1 and reader.unserved_blocks == 0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--if-checkout", type=Path, default=Path(__file__).resolve().parents[2] / "if")
    checkout = parser.parse_args().if_checkout
    failures = 0
    for tip in (71, 75):
        ok = at_floor(checkout, tip)
        failures += int(not ok)
        print("PASS" if ok else "FAIL", f"inclusive floor 71, tip={tip}")
    for height, restart, lag, first in (
        (10000, True, 0, 10), (90, False, 10, 10), (90, True, 10, 10), (90, True, 9, 10),
        (90, True, 70, 70), (90, True, 71, 71), (90, True, 80, 80), (90, True, 89, 89)
    ):
        with TemporaryDirectory() as tmp:
            floor, after, requested, final = trial(checkout, Path(tmp), height, restart, lag, first)
        ok = requested == ["B"] and final == height + 2 and after == height + 1
        failures += int(not ok)
        print("PASS" if ok else "FAIL", f"tip={height} restart={restart} lag={lag} floor={floor} "
              f"saved_after_lag={after} answer={requested} final={final}")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
