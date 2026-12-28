"""Is `for (@a <- x; @b <- y)` on this node a join of two channels, or two receives in sequence?

Runs inside the if-iter image against the test shard. For each separator (`;` and `&`): arm the receive
with nothing on either channel; send a value on x only; then let another receive try to take from x.
If the armed receive is a join it has consumed nothing and the second receive takes the value. If it is a
sequence it has already consumed the value from x and the second receive gets nothing.
Argument: any string that makes the contract name new.
"""
import json, sys, time
sys.path.insert(0, "/tests"); sys.path.insert(0, "/if")
from in_image import key_pair
from chain_llm import records
from f1r3fly.crypto import PrivateKey
from f1r3fly.par import par_value
from f1r3fly.util import create_deploy_data

key = PrivateKey.from_hex(key_pair()[1])
name = f"f1t3r.semi.{sys.argv[1]}"
INSTALL = '''new x, y, u, v in {
  contract @"NAME"(@op, reply) = {
    match op {
      "arm;" => { reply!("armed") | for (@a <- x; @b <- y) { @"NAME.fired"!([";", a, b]) } }
      "arm&" => { reply!("armed") | for (@a <- u & @b <- v) { @"NAME.fired"!(["&", a, b]) } }
      "put;" => { x!(1) | reply!("put") }
      "put&" => { u!(1) | reply!("put") }
      "take;" => for (@a <- x) { reply!(["took", a]) }
      "take&" => for (@a <- u) { reply!(["took", a]) }
    }
  } }'''.replace("NAME", name)


def send(op, term=None):
    term = term or 'new reply(`rho:system:deployId`) in { @"%s"!("%s", *reply) }' % (name, op)
    with records.connect("127.0.0.1:41411") as c:
        price, limit = c.resolve_deploy_phlo(None, 2_000_000)
        d = create_deploy_data(key, term, price, limit, c.show_blocks(1)[0].blockNumber, shard_id=records.SHARD_ID)
        i = c.send_deploy(d)
        block = records.wait_finalized(c, i, 240)
        time.sleep(3)
        data = c.get_data_at_deploy_id(i, block_hash=block)
        print(json.dumps({"op": op, "receipt": [par_value(p) for p in data.par] if data is not None else None}), flush=True)


send("install", INSTALL)
for sep in (";", "&"):
    for op in ("arm", "put", "take"):
        send(op + sep)
