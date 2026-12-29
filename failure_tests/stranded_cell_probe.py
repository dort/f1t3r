"""What happens on this node to a contract whose state is taken from its channel and not put back?

Runs inside the if-iter image against the test shard:

    docker run --rm --network host -u 1000 -e HOME=/tmp --entrypoint python \\
        -v "$PWD/failure_tests:/tests:ro" -v "$PWD/../if/chain_llm:/if/chain_llm:ro" \\
        -v "$PWD/test_shard/upstream/docker:/upstream:ro" if-iter -B /tests/stranded_cell_probe.py ANY-NEW-STRING

The contract keeps one number on a private channel `cell`, as our controllers keep their state. "count"
takes it, puts back the number plus one and replies. "silent" takes it and, when the number is 1, reaches a
branch that sends nothing: the number is not put back and no reply is sent. "peek" reads without taking.

Sequence: count, silent, count, peek. Each deploy's receipt is read at the block its finalized status
names, and the block's own entry for the deploy gives its error flag and cost. A deploy that waits for the
cell has no receipt; the probe waits 60 s for one after finalization before saying so.
"""
import json, sys, time
sys.path.insert(0, "/tests"); sys.path.insert(0, "/if")
from in_image import key_pair
from chain_llm import records
from f1r3fly.crypto import PrivateKey
from f1r3fly.par import par_value
from f1r3fly.util import create_deploy_data

key = PrivateKey.from_hex(key_pair()[1])
name = f"f1t3r.stranded.{sys.argv[1]}"
INSTALL = '''new cell in {
  cell!(0) |
  contract @"NAME"(@op, reply) = {
    match op {
      "count" => for (@n <- cell) { cell!(n + 1) | reply!(["count", n + 1]) }
      "silent" => for (@n <- cell) {
        match n {
          1 => Nil
          _ => { cell!(n) | reply!(["kept", n]) }
        }
      }
      "peek" => for (@n <<- cell) { reply!(["peek", n]) }
    }
  } }'''.replace("NAME", name)


def send(op, term=None):
    term = term or 'new reply(`rho:system:deployId`) in { @"%s"!("%s", *reply) }' % (name, op)
    with records.connect("127.0.0.1:41411") as c:
        price, limit = c.resolve_deploy_phlo(None, 2_000_000)
        d = create_deploy_data(key, term, price, limit, c.show_blocks(1)[0].blockNumber,
                               timestamp_millis=int(time.time() * 1000), shard_id=records.SHARD_ID)
        i = c.send_deploy(d)
        block = records.wait_finalized(c, i, 240)
        entry = [(e.errored, e.cost) for e in c.show_block(block).deploys if e.sig == i]
        receipt, deadline = None, time.monotonic() + (60 if term.startswith("new reply") else 5)
        while receipt is None and time.monotonic() < deadline:
            data = c.get_data_at_deploy_id(i, block_hash=block)
            receipt = [par_value(p) for p in data.par] if data is not None and data.par else None
            if receipt is None:
                time.sleep(5)
        print(json.dumps({"op": op, "finalized": True, "errored": entry[0][0], "phlo": entry[0][1],
                          "receipt": receipt}), flush=True)


send("install", INSTALL)
for op in ("count", "silent", "count", "peek"):
    send(op)
