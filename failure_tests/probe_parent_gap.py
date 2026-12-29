"""Can a restart skip unseen ancestors of temporarily unavailable parents?

Uses the sibling if bridge and reader, synthetic blocks and an answer recorder.
All files live in a temporary directory. No node, credentials or provider.
"""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as Row
from unittest.mock import Mock

from probe_held_restart import modules


class Unavailable(Exception):
    pass


def trial(checkout, root, missing, restart, pin, second_gap=None):
    records, bridge = modules(checkout)
    records.F1r3flyClientException = Unavailable
    tip, gap, request = 90, 70, 10
    key = root / "placeholder"
    key.write_text("synthetic")
    args = Row(state_dir=root, signing_key_file=key, iter_public_key="iter", owner_public_key="owner",
               provider_url=None, provider_key_file=None, send_attempt_headers=False,
               node_grpc_address=None, start_height=1)
    node = Mock()
    records.connect = lambda _: node
    row = records.request_record("session", 1, b"{}")

    def block_id(height, index):
        return f"{height * 3 + index:064x}"

    def block(height, index):
        if height == gap and index < missing:
            raise Unavailable()
        parents = [block_id(height - 1, i) for i in range(3)] if height > 1 else []
        deploys = []
        if (height, index) == (request, 2):
            deploys.append(Row(sig="B", deployer="iter", errored=False, term=records.record_term(row)))
        return Row(blockInfo=Row(blockNumber=height, blockHash=block_id(height, index),
                                 parentsHashList=parents), deploys=deploys)

    node.last_finalized_block.side_effect = lambda: block(tip, 0)
    node.show_block.side_effect = lambda name: block(*divmod(int(name, 16), 3))
    node.deploy_finalization_status.return_value = Row(state=records.DEPLOY_STATE_FINALIZED,
                                                      latestBlockHash=bytes.fromhex(block_id(request, 2)))
    node.get_data_at_deploy_id.return_value = Row(par=[row])
    observed = []

    def start():
        instance = bridge.Bridge(args)

        def answer(deploy, request):
            observed.append(deploy)
            instance.answered.add(deploy)

        instance.answer = answer
        return instance

    height_file = root / "next_height"
    instance = start()
    try:
        instance.serve_new_records()
        first = list(observed)
        if missing and (first or height_file.exists()):
            raise AssertionError("first incomplete walk answered or wrote a checkpoint")
        if second_gap is not None:
            # A restart during an incomplete recovery, either at the same
            # missing height or with a second gap deeper in the ancestry.
            gap = second_gap
            instance.serve_new_records()
            if observed or height_file.exists():
                raise AssertionError("second incomplete walk answered or wrote a checkpoint")
        checkpoint = int(height_file.read_text()) if height_file.exists() else None
        missing = 0  # all parents become readable
        if restart:
            instance.lock.close()
            if pin:  # positive control on this synthetic directory only
                height_file.write_text("1")
            instance = start()
        resume = instance.chain.from_height
        instance.serve_new_records()
        final = int(height_file.read_text())
        return checkpoint, first, resume, observed, final
    finally:
        instance.lock.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--if-checkout", type=Path, default=Path(__file__).resolve().parents[2] / "if")
    checkout = parser.parse_args().if_checkout
    failures = 0
    for missing, restart, pin, second in [(0, False, False, None), (1, False, False, None),
                                          (3, False, False, None), (3, True, False, None),
                                          (3, True, True, None), (3, True, False, 70),
                                          (3, True, False, 40)]:
        with TemporaryDirectory() as tmp:
            saved, first, resume, observed, final = trial(checkout, Path(tmp), missing, restart, pin, second)
        ok = (saved == (None if missing else 91) and first == ([] if missing else ["B"])
              and resume == 1 and observed == ["B"] and final == 91)
        failures += int(not ok)
        print("PASS" if ok else "FAIL", f"missing={missing}, restart={restart}, pin={pin}, second={second}, "
              f"first={first}, saved={saved}, reader floor={resume}, total={observed}, final={final}")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
