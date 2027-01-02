"""Compare a fresh scan with the final poll of a retry for rehearsal A6.

Use the finalized-record reader and optionally the exporter. All blocks, deploys, records
and roles are synthetic. No observer connection or signing is needed.
"""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import sys
from types import SimpleNamespace as Row
from unittest.mock import Mock, patch

from probe_held_restart import load, modules


def check(records, archive=None):
    request = records.request_record("fixture", 1, b"{}")
    answer = records.response_record("aa", "fixture", 1, "unknown")
    decision = records.supersede_record("aa", "owner")
    values = {"aa": [request], "bb": [answer], "cc": [decision]}
    blocks = {}

    def add(height, deploy, signer):
        name = f"{height:064x}"
        info = Row(blockNumber=height, blockHash=name, parentsHashList=list(blocks)[-1:], timestamp=height * 1000)
        row = Row(sig=deploy, deployer=signer, errored=False, term=records.record_term(values[deploy][0]))
        blocks[name] = Row(blockInfo=info, deploys=[row])
        return name

    locations = {"aa": add(1, "aa", "iter"), "bb": add(2, "bb", "bridge"), "cc": add(3, "cc", "owner")}
    node = Mock()
    node.last_finalized_block.return_value = blocks[locations["cc"]]
    node.show_block.side_effect = blocks.__getitem__
    node.deploy_finalization_status.side_effect = lambda deploy: Row(
        state=records.DEPLOY_STATE_FINALIZED, latestBlockHash=bytes.fromhex(locations[deploy]))

    def data(deploy, *, block_hash):
        assert block_hash == locations[deploy]
        return Row(par=values[deploy])

    node.get_data_at_deploy_id.side_effect = data

    def scan():
        return records.FinalizedRecords(node, ["iter", "bridge", "owner"], 1)

    def poll(reader):
        return [deploy for deploy, _, _ in reader.poll()], reader.complete

    # Data for the request arrives after the response and closure.
    reader = scan()
    values["aa"] = []
    assert poll(reader) == (["bb", "cc"], False)
    signers = {name: name for name in ("iter", "bridge", "owner")}
    if archive:
        try:
            archive.export(node, signers, 1)
        except archive.Incomplete as exc:
            assert "aa" in str(exc)
        else:
            raise AssertionError("wrote an incomplete export")
    values["aa"] = [request]
    assert poll(reader) == (["aa"], True)
    assert poll(scan()) == (["aa", "bb", "cc"], True)
    if archive:
        rows, closing = archive.read(archive.export(node, signers, 1))
        assert [row["deploy_id"] for row in rows] == ["aa", "bb", "cc"]
        assert closing["tip_block"] == locations["cc"]
    print("complete retry returned aa alone, fresh scan returned aa bb cc")

    # One deploy with two request maps. Neither can be identified by
    # the response naming that deploy. Try both orders of the maps.
    other = records.request_record("fixture", 2, b"{}")
    deploy = blocks[locations["aa"]].deploys[0]
    deploy.term = (deploy.term.removesuffix(" }") + " | deployId!("
                   + records.record_term(other).split("deployId!(", 1)[1])
    for pair in ([request, other], [other, request]):
        values["aa"] = pair
        reader = scan()
        assert poll(reader) == (["bb", "cc"], True)
        assert reader.ambiguous == [(1, "aa")]
        if archive:
            rows, closing = archive.read(archive.export(node, signers, 1))
            assert [row["record"] for row in rows if row.get("ambiguous")] == pair
            assert closing["records"] == 4
    print("two requests at aa, both orders complete with bb cc only and ambiguity at aa")
    if not archive:
        return

    # Defer the whole first block, including both ambiguous requests,
    # until a second deploy in that block has a final status.
    first = blocks[locations["aa"]]
    first.deploys.append(Row(sig="dd", deployer="iter", errored=False, term=records.record_term(request)))
    values["dd"] = [request]
    locations["dd"] = locations["aa"]
    finalized = node.deploy_finalization_status.side_effect
    node.deploy_finalization_status.side_effect = lambda key: (
        Row(state=records.DEPLOY_STATE_PENDING) if key == "dd" else finalized(key))
    calls = []
    reader = records.FinalizedRecords(node, list(signers), 1, on_record=lambda *args: calls.append(args))
    assert poll(reader) == (["bb", "cc"], False)
    assert [call[1] for call in calls] == ["bb", "cc"]
    node.deploy_finalization_status.side_effect = finalized
    assert poll(reader) == (["dd"], True)
    assert [(call[1], call[-1]) for call in calls[2:]] == [("dd", False), ("aa", True), ("aa", True)]
    rows, closing = archive.read(archive.export(node, signers, 1))
    assert [row["deploy_id"] for row in rows] == ["dd", "aa", "aa", "bb", "cc"]
    print("pending dd deferred aa and dd together, fresh export kept all five rows")

    # Report whether the file reader verifies these internal relationships.
    # No cut changes the row count, ordering or JSON formatting.
    for label, changes in (
        ("unmarked pair", [(1, "ambiguous", None), (2, "ambiguous", None)]),
        ("partially marked pair", [(1, "ambiguous", None)]),
        ("marked response", [(3, "ambiguous", True)]),
        ("two times for one block", [(2, "time", 1001)]),
        ("two signers for one deploy", [(1, "signer", "owner")]),
        ("different hash at the tip", [(5, "tip_block", "ff" * 32)]),
    ):
        altered = deepcopy([*rows, closing])
        for index, key, value in changes:
            if value is None:
                del altered[index][key]
            else:
                altered[index][key] = value
        text = "".join(json.dumps(line, sort_keys=True) + "\n" for line in altered)
        try:
            archive.read(text)
        except ValueError:
            print(label, "refused")
        else:
            print(label, "accepted")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--if-checkout", type=Path, default=Path(__file__).resolve().parents[2] / "if")
    parser.add_argument("--archive", action="store_true", help="also exercise the raw export and file reader")
    args = parser.parse_args()
    checkout = args.if_checkout.resolve()
    records = modules(checkout)[0]
    with patch.dict(sys.modules, {"chain_llm": Row(records=records)}):
        check(records, load("archive", checkout / "chain_llm/export_records.py") if args.archive else None)
