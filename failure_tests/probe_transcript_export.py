"""Compare a fresh scan with the final poll of a retry for rehearsal A6.

Only the existing finalized-record reader runs. All blocks, deploys, records
and roles are synthetic. No observer connection or signing is needed.
"""
import argparse
from pathlib import Path
from types import SimpleNamespace as Row
from unittest.mock import Mock

from probe_held_restart import modules


def check(records):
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
    values["aa"] = [request]
    assert poll(reader) == (["aa"], True)
    assert poll(scan()) == (["aa", "bb", "cc"], True)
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
    print("two requests at aa, both orders complete with bb cc only and ambiguity at aa")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--if-checkout", type=Path, default=Path(__file__).resolve().parents[2] / "if")
    check(modules(parser.parse_args().if_checkout.resolve())[0])
