"""Offline review of the pre-call claim proposal at dort/if c1c42ba.

Use the reference record reader and bridge decisions. Blocks, deploy
statuses, claims and clocks are synthetic. No consensus or provider runs.
"""
import argparse
from contextlib import closing, redirect_stdout
from hashlib import sha256
from io import StringIO
from itertools import permutations
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as Row
from unittest.mock import Mock

from probe_held_restart import modules
from probe_review import complete_scan, fake_deploy


def first_claims(records):
    """One attempt, two bridge writers. Include a second carrier of the same deploy."""
    request = records.request_record("fixture", 1, b"{}")
    claim = dict(kind="claim", session="fixture", attempt=1, request="aa",
                 request_sha256=sha256(b"{}").hexdigest())
    data = {"aa": request, "01": dict(claim, mark="old"), "02": dict(claim, mark="new")}

    def block(height, name, parents, *ids):
        deploys = [Row(sig=sig, deployer="iter" if sig == "aa" else "bridge", errored=False,
                       term=records.record_term(data[sig])) for sig in ids]
        return Row(blockInfo=Row(blockNumber=height, blockHash=name, parentsHashList=parents), deploys=deploys)

    def read(parents, displayed, *, together=False):
        blocks = {
            "00": block(1, "00", [], "aa"),
            "10": block(2, "10", ["00"], "01"),
            "20": block(2, "20", ["00"], "02"),
            "30": block(2, "30", ["00"], "01"),
        }
        location = {"aa": "00", "01": displayed, "02": "20"}
        if together:
            blocks["20"] = block(2, "20", ["00"], "02", "01")
            location["01"] = "20"
        node = Mock()
        node.last_finalized_block.return_value = block(3, "40", list(parents))
        node.show_block.side_effect = blocks.__getitem__
        node.get_data_at_deploy_id.side_effect = lambda sig, block_hash: Row(par=[data[sig]])
        node.deploy_finalization_status.side_effect = lambda sig: Row(
            state=records.DEPLOY_STATE_FINALIZED, latestBlockHash=bytes.fromhex(location[sig]))
        claims = []

        def keep(block, sig, signer, record, left_out):
            assert not left_out
            if signer == "bridge" and record["kind"] == "claim":
                pos, = (i for i, deploy in enumerate(block.deploys) if deploy.sig == sig)
                info = block.blockInfo
                claims.append(((info.blockNumber, info.blockHash, pos), record["mark"]))

        reader = records.FinalizedRecords(node, ["iter", "bridge"], 1, on_record=keep)
        found = reader.poll()
        assert reader.complete and found[0] == ("aa", "iter", request)
        return [name for _, name in sorted(claims)]

    for parents in permutations(("10", "20", "30")):
        # Identical blocks and finalized signatures. Change only the
        # status display hash of 01, as if frozen with a different view.
        assert read(parents, "10") == ["old", "new"]
        assert read(parents, "30") == ["new", "old"]
    assert read(["20"], "20", together=True) == ["new", "old"]
    # A reader can finish a walk while skipping a finalized deploy:
    # it encountered 01, but its named carrier is outside the walk.
    assert read(["10"], "30") == []
    assert read(["10", "20"], "30") == ["new"]
    # A new ancestor on a later walk can sort before the old minimum.
    assert read(["20"], "10") == ["new"]
    assert read(["10", "20"], "10") == ["old", "new"]


def decisions(records, bridge, root):
    """Test closure on a fresh poll, and what today's published releases leave out."""
    placeholder = root / "placeholder"
    placeholder.write_text("synthetic")
    records.connect = lambda _: Mock()
    records.sign_record = lambda client, key, record: fake_deploy(record)
    records.wait_finalized = lambda *args: None
    bridge.time = Row(time=lambda: 100_000)

    def worker(name):
        return bridge.Bridge(Row(state_dir=root / name, signing_key_file=placeholder, iter_public_key="iter",
                                 owner_public_key="owner", provider_url=None, provider_key_file=None,
                                 send_attempt_headers=False, node_grpc_address=None, start_height=1))

    request = ("aa", "iter", records.request_record("fixture", 1, b"{}"))
    owner = ("cc", "owner", records.supersede_record("aa", "owner"))
    for index, rows in enumerate(([request], [owner, request], [request, owner])):
        instance = worker(str(index))
        with closing(instance.lock):
            instance.chain = complete_scan(*rows)
            instance.answer = Mock()
            instance.serve_new_records()
            assert instance.answer.call_count == (index == 0)
            assert ("aa" in instance.answered) == (index != 0)

    # A rebuilt hold without its refused decision can become a fresh
    # allowance. Read the same finalized records with three local copies.
    for outcome in ("unknown", "rejected"):
        rows = [request]
        if outcome == "rejected":
            rows = [("da", "iter", records.request_record("fixture", 1, b"{ }")),
                    ("db", "bridge", records.response_record("da", "fixture", 1, "answered", 200, b"{}")),
                    request]
        refused = records.release_record("aa", "ee", "refused", "one-per-step")
        rows += [("dd", "bridge", records.response_record("aa", "fixture", 1, outcome)),
                 ("ee", "iter", records.supersede_record("aa", "retry")),
                 ("ff", "bridge", refused),
                 ("bb", "iter", records.request_record("fixture", 2, b"{}"))]
        for restored in ("neither", "hold", "both"):
            instance = worker(outcome + restored)
            with closing(instance.lock):
                instance.chain = complete_scan(*rows)
                instance.answer = Mock()
                if restored != "neither":
                    instance.unresolved.add("aa")
                if restored == "both":
                    instance.allowance["decisions"]["ee"] = dict(
                        request="aa", decision="refused", rule="one-per-step", time=1, published=True)
                instance.serve_new_records()
                if restored == "both":
                    assert instance.unresolved == {"aa"}
                    instance.client.send_deploy.assert_not_called()
                    instance.answer.assert_not_called()
                else:
                    assert not instance.unresolved
                    instance.answer.assert_called_once_with("bb", rows[-1][2])
                    decision = instance.allowance["decisions"]["ee"]
                    assert decision["decision"] == "honoured"
                    assert decision["rule"] == ("not-held" if restored == "neither" else "within-bounds")

    # Two histories with identical releases. Only the first decision's
    # local clock differs. Both could finalize in the same later block.
    histories = []
    for offset in (-1, 1):
        instance = worker(f"time{offset}")
        with closing(instance.lock):
            issued = []
            instance.client.send_deploy.side_effect = lambda d: issued.append(json.loads(d.SerializeToString()))
            for i, at in enumerate((13_600 + offset, 20_000, 40_000, 60_000, 80_000, 100_000)):
                # Each new hold follows a different completed tool step.
                bridge.time.time = lambda: at
                instance.allowance["sequence"] += 1
                instance.allowance["step_ended"] = instance.allowance["sequence"]
                target, proposal = f"a{i}", f"b{i}"
                instance.unresolved.add(target)
                allowed = instance.automatic_release(proposal, target)
                assert allowed == (i < 5 or offset == -1)
                if allowed:
                    instance.unresolved.remove(target)
            histories.append(issued)
    earlier, later = histories
    assert earlier[:5] == later[:5]
    assert earlier[5] == records.release_record("a5", "b5", "honoured", "within-bounds")
    assert later[5] == records.release_record("a5", "b5", "refused", "five-per-day")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--if-checkout", type=Path, default=Path(__file__).resolve().parents[2] / "if")
    records, bridge = modules(parser.parse_args().if_checkout.resolve())
    first_claims(records)
    with TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
        decisions(records, bridge, Path(tmp))
    print("Six parent orders. The selected carrier changed the first claim in all six.")
    print("A complete walk missed a claim. A new parent changed the minimum.")
    print("Unknown and rejected both needed the prior refusal as well as the hold.")
    print("Owner closure suppressed dispatch in both orders. Five identical releases gave opposite sixth decisions.")
