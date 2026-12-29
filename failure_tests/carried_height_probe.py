"""Which block height does a deploy see through `rho:block:data` when it was rejected at a merge and carried again?

Runs inside the if-iter image against the test shard:

    docker run --rm --network host -u 1000 -e HOME=/tmp --entrypoint python \\
        -v "$PWD/failure_tests:/tests:ro" -v "$PWD/../if/chain_llm:/if/chain_llm:ro" \\
        -v "$PWD/test_shard/upstream/docker:/upstream:ro" if-iter -B /tests/carried_height_probe.py ANY-NEW-STRING

The contract keeps a counter on one private channel. "stamp" takes it, reads the block number from
`rho:block:data`, puts the counter back plus one and replies [counter, block number]. Two "stamp" deploys
from two keys are sent at the same moment through the deploy queues of validators 1 and 2. Both touch the
one channel, so when they land in sibling blocks the node rejects one and carries it again some heights
later. For each deploy the probe prints the reply, the number of the block its finalized status names, and
that block's entry (error flag, phlo). Repeated for several rounds, since a pair does not always collide.
"""
import json, sys, threading, time
sys.path.insert(0, "/tests"); sys.path.insert(0, "/if")
from in_image import key_pair
from chain_llm import records
from f1r3fly.crypto import PrivateKey
from f1r3fly.par import par_value
from f1r3fly.util import create_deploy_data

keys = [PrivateKey.from_hex(k) for k in key_pair()[:2]]
name = f"f1t3r.height.{sys.argv[1]}"
INSTALL = '''new cell in {
  cell!(0) |
  contract @"NAME"(@op, reply) = {
    new data(`rho:block:data`), seen in {
      data!(*seen) |
      for (@number, _, _ <- seen; @n <- cell) { cell!(n + 1) | reply!([n, number]) }
    }
  } }'''.replace("NAME", name)
CALL = 'new reply(`rho:system:deployId`) in { @"%s"!("stamp", *reply) }' % name


def send(queue, key, term, at, out):
    with records.connect(f"127.0.0.1:414{queue}1") as c:
        price, limit = c.resolve_deploy_phlo(None, 2_000_000)
        height = c.show_blocks(1)[0].blockNumber
        d = create_deploy_data(key, term, price, limit, height, timestamp_millis=int(time.time() * 1000) // 8 * 8 + queue,
                               shard_id=records.SHARD_ID)
        time.sleep(max(0, at - time.time()))
        i = c.send_deploy(d)
        block = records.wait_finalized(c, i, 300)
        info = c.show_block(block)
        entry = [(e.errored, e.cost) for e in info.deploys if e.sig == i]
        receipt, deadline = None, time.monotonic() + 30
        while receipt is None and time.monotonic() < deadline and term is CALL:
            data = c.get_data_at_deploy_id(i, block_hash=block)
            receipt = [par_value(p) for p in data.par] if data is not None and data.par else None
            if receipt is None:
                time.sleep(3)
        out.append({"queue": queue, "deploy": i[:16], "sent_at_height": height, "block": info.blockInfo.blockNumber,
                    "errored": entry[0][0], "phlo": entry[0][1], "reply_counter_and_height": receipt and receipt[0]})


out = []
send(1, keys[0], INSTALL, 0, out)
print(json.dumps(out[0]), flush=True)
for round_number in range(int(sys.argv[2]) if len(sys.argv) > 2 else 4):
    out, at = [], time.time() + 4
    threads = [threading.Thread(target=send, args=(q, k, CALL, at, out)) for q, k in zip((1, 2), keys)]
    [t.start() for t in threads]; [t.join() for t in threads]
    for row in sorted(out, key=lambda r: r["queue"]):
        print(json.dumps(dict(row, round=round_number)), flush=True)
