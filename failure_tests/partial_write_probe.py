"""Does a deploy that runs out of phlo leave behind the sends it made before it stopped?

Runs inside the if-iter image against the test shard:

    docker run --rm --network host -u 1000 -e HOME=/tmp --entrypoint python \\
        -v "$PWD/failure_tests:/tests:ro" -v "$PWD/../if/chain_llm:/if/chain_llm:ro" \\
        -v "$PWD/test_shard/upstream/docker:/upstream:ro" if-iter -B /tests/partial_write_probe.py

With a key of its own it sends two writers with the same chain of steps: send a value on a first public
name; peek at it, then send a value on a second name; peek at that, then take a last step. The control's
last step sends a third value. The other's last step starts a loop that runs until its phlo is gone.
Readers, each a deploy, then peek at one name each and store at their deploy ID the string "ran" and, if
the name holds a value, that value. Every observation is taken from the block that the deploy's finalized
status names. The question is what the readers of the second writer's two names return.
"""
import json, re, sys, time, uuid
sys.path.insert(0, "/tests"); sys.path.insert(0, "/if")
from pathlib import Path
from chain_llm import fund, records
from f1r3fly.crypto import PrivateKey
from f1r3fly.par import par_value
from f1r3fly.util import create_deploy_data

key = PrivateKey.generate()
env = dict(re.findall(r"^(\w+)=(\S+)$", Path("/upstream/.env").read_text(), re.MULTILINE))
Path("/tmp/payer.key").write_text(env["VALIDATOR4_PRIVATE_KEY"])
fund.AMOUNT, fund.MINIMUM_BALANCE = 10**10, 10**9
sys.argv = ["fund", "--from-key-file", "/tmp/payer.key", "--to-public-key", key.get_public_key().to_hex(),
            "--node-grpc-address", "127.0.0.1:41411", "--observer-grpc-address", "127.0.0.1:41451"]
fund.main()
tag = uuid.uuid4().hex
name = lambda part: '@["partial_write_probe", "%s", "%s"]' % (tag, part)


def send(term, limit):
    with records.connect("127.0.0.1:41411") as c:
        price, limit = c.resolve_deploy_phlo(None, limit)
        d = create_deploy_data(key, term, price, limit, c.show_blocks(1)[0].blockNumber,
                               timestamp_millis=int(time.time() * 1000), shard_id=records.SHARD_ID)
        return c.send_deploy(d)


def verdict(deploy_id):
    """The deploy's entry in the block that its finalized status names. If the node gives no finalized
    status in time, the row says so and names any block entry found by scanning, which may be on a branch
    that is not the final one. (Codex's review: the first version always scanned.)"""
    with records.connect("127.0.0.1:41411") as c:
        try:
            block = records.wait_finalized(c, deploy_id, 240)
        except Exception as error:
            row = {"finalized status": f"none: {type(error).__name__}: {str(error)[:120]}"}
            for info in c.show_blocks(60):
                for e in c.show_block(info.blockHash).deploys:
                    if e.sig == deploy_id:
                        row.setdefault("entries found by scanning", []).append(
                            dict(height=info.blockNumber, block=info.blockHash[:16], errored=e.errored, phlo=e.cost))
            return row
        e = [e for e in c.show_block(block).deploys if e.sig == deploy_id][0]
        height = [i.blockNumber for i in c.show_blocks(60) if i.blockHash == block]
        return dict(block=block, height=height[0] if height else None, errored=e.errored,
                    system_error=e.systemDeployError, phlo=e.cost)


# Each step peeks at the value the previous step sent, so in both writers the first send must have
# happened before the second, and the second before the last step. (Codex's review: in the first version
# neither send had to precede the loop.) The control's last step sends a third value and stops.
chain = "%s!(1) | for (@_ <<- %s) { %s!(2) | for (@_ <<- %s) { %s } }"
control = send(chain % (name("c1"), name("c1"), name("c2"), name("c2"), name("c3") + "!(3)"), 2_000_000)
print(json.dumps(dict(writer="control", **verdict(control))), flush=True)
time.sleep(2)
failing = send("new loop in { contract loop(@n) = { loop!(n + 1) } | %s }"
               % (chain % (name("f1"), name("f1"), name("f2"), name("f2"), "loop!(0)")), 200_000)
print(json.dumps(dict(writer="runs out of phlo", deploy=failing[:16], **verdict(failing))), flush=True)
for part in ("c1", "c2", "c3", "f1", "f2"):
    time.sleep(2)
    i = send('new reply(`rho:system:deployId`) in { reply!("ran") | for (@v <<- %s) { reply!(v) } }' % name(part), 2_000_000)
    found = verdict(i)
    row = dict(reader=part)
    if "block" not in found:
        row.update(found)
    else:
        time.sleep(4)
        with records.connect("127.0.0.1:41451") as c:
            data = c.get_data_at_deploy_id(i, block_hash=found["block"])
        row.update(block=found["block"][:16], height=found["height"], errored=found["errored"], phlo=found["phlo"],
                   stored=sorted(map(str, (par_value(p) for p in data.par))) if data is not None else None)
    print(json.dumps(row), flush=True)
