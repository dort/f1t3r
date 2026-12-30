"""Does a deploy that runs out of phlo leave behind the sends it made before it stopped?

Runs inside the if-iter image against the test shard:

    docker run --rm --network host -u 1000 -e HOME=/tmp --entrypoint python \\
        -v "$PWD/failure_tests:/tests:ro" -v "$PWD/../if/chain_llm:/if/chain_llm:ro" \\
        -v "$PWD/test_shard/upstream/docker:/upstream:ro" if-iter -B /tests/partial_write_probe.py

With a key of its own it sends two writers. The control sends one value on each of two public names and
has phlo to spare. The other sends a value on a third name, then one on a fourth, then loops until its
phlo is gone. Four readers, each a deploy, then peek at one name each and store at their deploy ID the
string "ran" and, if the name holds a value, that value. The question is what the third and fourth
readers return.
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


def entry(deploy_id, seconds):
    """The deploy's entry in a finalized block, found by walking the observer's newest blocks."""
    deadline = time.time() + seconds
    while time.time() < deadline:
        with records.connect("127.0.0.1:41451") as c:
            final = c.last_finalized_block().blockInfo.blockNumber
            for info in c.show_blocks(40):
                if info.blockNumber > final:
                    continue
                for e in c.show_block(info.blockHash).deploys:
                    if e.sig == deploy_id:
                        return dict(height=info.blockNumber, block=info.blockHash, errored=e.errored,
                                    system_error=e.systemDeployError, phlo=e.cost)
        time.sleep(5)
    return None


control = send("%s!(1) | %s!(2)" % (name("c1"), name("c2")), 2_000_000)
print(json.dumps(dict(writer="control", **{k: v for k, v in (entry(control, 240) or {"not found": True}).items() if k != "block"})), flush=True)
time.sleep(2)
failing = send("new step, loop in { %s!(1) | step!(0) | for (_ <- step) { %s!(2) | loop!(0) } | "
               "contract loop(@n) = { loop!(n + 1) } }" % (name("f1"), name("f2")), 200_000)
print(json.dumps(dict(writer="runs out of phlo", **{k: v for k, v in (entry(failing, 240) or {"not found": True}).items() if k != "block"})), flush=True)
for part in ("c1", "c2", "f1", "f2"):
    time.sleep(2)
    i = send('new reply(`rho:system:deployId`) in { reply!("ran") | for (@v <<- %s) { reply!(v) } }' % name(part), 2_000_000)
    found = entry(i, 240)
    row = dict(reader=part)
    if found is None:
        row["not found"] = True
    else:
        time.sleep(4)
        with records.connect("127.0.0.1:41451") as c:
            data = c.get_data_at_deploy_id(i, block_hash=found["block"])
        row.update(errored=found["errored"], phlo=found["phlo"],
                   stored=sorted(map(str, (par_value(p) for p in data.par))) if data is not None else None)
    print(json.dumps(row), flush=True)
