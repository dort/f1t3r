"""One side of race_starts.py, run inside the first project's `if-iter` image.

Reads {"run", "queue", "ref", "send_at"} from standard input. Signs a Start
command for the staged controller of that run, waits until the wall-clock time
`send_at`, sends the deploy to the given test queue and then only observes: the
deploy's finalization status on the queue until it is no longer pending, the
block it names, and the data at the deploy's own name in that block as the
observer serves it. It prints one JSON line and never retries.

While it waits it also looks through the node's newest blocks for the deploy.
For every block that carries it, the "carrier", it reads at once the data at the
deploy's own name in that block. A deploy that loses a conflict at the merge is
carried twice: by a first block, in whose own state it succeeded, and by a later
block after the node retries it. `carriers` in the output shows what a worker
would have read at each.
"""
import json
import sys
import time

sys.path.insert(0, "/tests")
sys.path.insert(0, "/if")
sys.path.insert(0, "/probe")


def main():
    from in_image import key_pair
    from chain_llm import records
    from f1r3fly.crypto import PrivateKey
    from f1r3fly.par import par_value
    from f1r3fly.pb import DeployServiceCommon_pb2 as pb
    from f1r3fly.util import create_deploy_data
    from rholang.deploy import OBSERVER, QUEUES
    from rholang.staged import Command, term

    request = json.load(sys.stdin)
    private = key_pair()[0]
    states = {getattr(pb, name): name for name in dir(pb) if name.startswith("DEPLOY_STATE_")}
    out = {"queue": request["queue"], "ref": request["ref"]}
    with records.connect(QUEUES[request["queue"]]) as client:
        price, limit = client.resolve_deploy_phlo(None, 1_000_000)
        height = client.show_blocks(1)[0].blockNumber
        deploy = create_deploy_data(PrivateKey.from_hex(private),
                                    term(request["run"], Command("Start", "model", ref=request["ref"])),
                                    price, limit, height, shard_id=records.SHARD_ID)
        time.sleep(max(0, request["send_at"] - time.time()))
        out["sent_at"] = time.time()
        out["deploy"] = deploy_id = client.send_deploy(deploy)
        deadline = time.monotonic() + 300
        carriers = {}
        while True:
            for light in client.show_blocks(6):
                if light.blockHash in carriers:
                    continue
                block = client.show_block(light.blockHash)
                if any(d.sig == deploy_id for d in block.deploys):
                    data = client.get_data_at_deploy_id(deploy_id, block_hash=light.blockHash)
                    receipts = [par_value(par) for par in data.par] if data is not None else None
                    carriers[light.blockHash] = {
                        "block_number": light.blockNumber, "sender": block.blockInfo.sender[:8],
                        "status_when_seen": states.get(client.deploy_finalization_status(deploy_id).state),
                        "receipts": [(r.get("kind"), r.get("request")) for r in receipts] if receipts else receipts}
            status = client.deploy_finalization_status(deploy_id)
            if status.state != pb.DEPLOY_STATE_PENDING or time.monotonic() > deadline:
                break
            time.sleep(0.5)
        out["carriers"] = [dict(block=block_hash[:10], **seen) for block_hash, seen in carriers.items()]
        out["state"], out["block"] = states.get(status.state, status.state), status.latestBlockHash.hex()
    if out["block"]:
        with records.connect(OBSERVER) as observer:
            time.sleep(10)  # the observer finalizes a moment after the validator
            block = observer.show_block(out["block"])
            out["block_number"], out["block_sender"] = block.blockInfo.blockNumber, block.blockInfo.sender[:16]
            out["errored_in_block"] = [d.errored for d in block.deploys if d.sig == deploy_id]
            out["observer_state"] = states.get(observer.deploy_finalization_status(deploy_id).state)
            data = observer.get_data_at_deploy_id(deploy_id, block_hash=out["block"])
            out["receipts_at_block"] = [par_value(par) for par in data.par] if data is not None else None
    print(json.dumps(out))


if __name__ == "__main__":
    main()
