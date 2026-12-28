"""Does a read that takes the live cell and puts it back conflict with a concurrent turn, where a peek does not?

Runs inside the if-iter image against the test shard. A small contract with a counter cell and a book cell.
Three kinds of read, each sent at the same moment as a Turn (which takes the cell and puts back n + 1),
the read through queue 1 with the first development key, the Turn through queue 2 with the second:
    take     for (@c <- cell) { for (@b <<- book) { cell!(c) | reply } }        (rholang/review.rho's form)
    peeks    for (@c <<- cell) { for (@b <<- book) { reply } }                  (two separate peeks)
    join     for (@c <<- cell & @b <<- book) { reply }                          (one peek of both)
Prints one JSON line per deploy. Merge rejections are read from the validators' logs by the caller.
Argument: any string that makes the contract name new; rounds per kind (default 4).
"""
import json, sys, threading, time
sys.path.insert(0, "/tests"); sys.path.insert(0, "/if")
from in_image import key_pair
from chain_llm import records
from f1r3fly.crypto import PrivateKey
from f1r3fly.par import par_value
from f1r3fly.util import create_deploy_data

QUEUES = {1: "127.0.0.1:41411", 2: "127.0.0.1:41421"}
keys = [PrivateKey.from_hex(k) for k in key_pair()[:2]]
name = f"f1t3r.read.{sys.argv[1]}"
rounds = int(sys.argv[2]) if len(sys.argv) > 2 else 4
INSTALL = '''new cell, book in { cell!(0) | book!("b0") |
  contract @"NAME"(@op, reply) = {
    match op {
      "Turn" => for (@c <- cell) { cell!(c + 1) | reply!({"kind": "Turn", "count": c + 1}) }
      "take" => for (@c <- cell) { for (@b <<- book) { cell!(c) | reply!({"kind": "Read", "how": "take", "count": c, "book": b}) } }
      "peeks" => for (@c <<- cell) { for (@b <<- book) { reply!({"kind": "Read", "how": "peeks", "count": c, "book": b}) } }
      "join" => for (@c <<- cell & @b <<- book) { reply!({"kind": "Read", "how": "join", "count": c, "book": b}) }
    }
  } }'''.replace("NAME", name)
lock = threading.Lock()


def send(label, op, signer, queue, send_at=0, term=None):
    term = term or 'new reply(`rho:system:deployId`) in { @"%s"!("%s", *reply) }' % (name, op)
    out = {"label": label, "op": op, "queue": queue}
    try:
        with records.connect(QUEUES[queue]) as c:
            price, limit = c.resolve_deploy_phlo(None, 2_000_000)
            stamp = int(time.time() * 1000) // 8 * 8 + queue
            d = create_deploy_data(keys[signer], term, price, limit, c.show_blocks(1)[0].blockNumber,
                                   timestamp_millis=stamp, shard_id=records.SHARD_ID)
            time.sleep(max(0, send_at - time.time()))
            started = time.monotonic()
            out["deploy"] = i = c.send_deploy(d)
            block = records.wait_finalized(c, i, 240)
            out["ms"] = round((time.monotonic() - started) * 1000)
            out["block"] = c.show_block(block).blockInfo.blockNumber
            data = c.get_data_at_deploy_id(i, block_hash=block)
            out["receipt"] = [par_value(p) for p in data.par] if data is not None else None
    except Exception as error:
        out["error"] = f"{type(error).__name__}: {str(error)[:200]}"
    with lock:
        print(json.dumps(out), flush=True)


send("install", "install", 0, 1, term=INSTALL)
for how in ("take", "peeks", "join"):
    for n in range(rounds):
        at = time.time() + 8
        pair = [threading.Thread(target=send, args=(f"{how} {n}", how, 0, 1, at)),
                threading.Thread(target=send, args=(f"{how} {n}", "Turn", 1, 2, at))]
        [t.start() for t in pair]; [t.join() for t in pair]
