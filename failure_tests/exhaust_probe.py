"""What a deploy that exhausts its phlo limit leaves behind. Runs inside the if-iter image against the test shard;
see docs/handoffs/iterfly_review_queue_taken_by_claude.md. Argument: any string that makes the contract name new."""
import json, sys, time
sys.path.insert(0, "/tests"); sys.path.insert(0, "/if")
from in_image import key_pair
from chain_llm import records
from f1r3fly.crypto import PrivateKey
from f1r3fly.par import par_value
from f1r3fly.pb import DeployServiceCommon_pb2 as pb
from f1r3fly.util import create_deploy_data
states = {getattr(pb, n): n for n in dir(pb) if n.startswith("DEPLOY_STATE_")}
key = PrivateKey.from_hex(key_pair()[1])
run = sys.argv[1]
def send(term, limit):
    with records.connect("127.0.0.1:41411") as c:
        price, _ = c.resolve_deploy_phlo(None, limit)
        d = create_deploy_data(key, term, price, limit, c.show_blocks(1)[0].blockNumber, shard_id=records.SHARD_ID)
        i = c.send_deploy(d)
        try: block = records.wait_finalized(c, i, 240)
        except Exception as e: return {"deploy": i[:16], "wait": f"{type(e).__name__}: {str(e)[:120]}"}
    with records.connect("127.0.0.1:41451") as o:
        time.sleep(4)
        shown = o.show_block(block)
        mine = [x for x in shown.deploys if x.sig == i]
        data = o.get_data_at_deploy_id(i, block_hash=block)
        st = o.deploy_status(i) if hasattr(o, "deploy_status") else None
        return {"deploy": i[:16], "limit": limit, "block": shown.blockInfo.blockNumber, "errored": [x.errored for x in mine],
                "cost": [x.cost for x in mine], "systemDeployError": [x.systemDeployError for x in mine],
                "receipt": [par_value(p) for p in data.par] if data is not None else None}
name = f"f1t3r.exhaust.{run}"
install = 'new cell in { cell!(0) | contract @"%s"(@n, reply) = { for (@c <- cell) { new loop, done in { loop!(n, 0) | contract loop(@k, @acc) = { if (k == 0) { done!(acc) } else { loop!(k - 1, acc + k) } } | for (@s <- done) { cell!(c + 1) | reply!({"kind": "Counted", "count": c + 1, "sum": s}) } } } } | contract @"%s.read"(reply) = { for (@c <<- cell) { reply!({"kind": "Read", "count": c}) } } }' % (name, name)
call = lambda n: 'new reply(`rho:system:deployId`) in { @"%s"!(%d, *reply) }' % (name, n)
read = 'new reply(`rho:system:deployId`) in { @"%s.read"!(*reply) }' % name
for label, term, limit in (("install", install, 5_000_000), ("small work, ample limit", call(5), 5_000_000), ("read", read, 1_000_000),
                           ("large work, limit too low", call(400), 30_000), ("read after exhaustion", read, 1_000_000),
                           ("same large work, ample limit", call(400), 20_000_000), ("read", read, 1_000_000)):
    print(label, json.dumps(send(term, limit)), flush=True)
