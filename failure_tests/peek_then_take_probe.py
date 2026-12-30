"""Can another deploy take a value between one deploy's peek at it and that deploy's later take?

Runs inside the if-iter image against the test shard:

    docker run --rm --network host -u 1000 -e HOME=/tmp --entrypoint python \\
        -v "$PWD/failure_tests:/tests:ro" -v "$PWD/../if/chain_llm:/if/chain_llm:ro" \\
        -v "$PWD/test_shard/upstream/docker:/upstream:ro" if-iter -B /tests/peek_then_take_probe.py 4

Each round puts one value on a fresh public name and waits for that to be final. Then two deploys, signed
by two keys of the probe's own, are sent at the same moment. A peeks at the value and stores "A peeked";
counts to 300 through a private contract; then takes the value and stores "A took". B takes the value
and stores "B took". Half the rounds send both through deploy queue 1, half send A through queue 1 and
B through queue 2. A deploy that waits for a value that is gone stores nothing further.

If a deploy runs as a unit, A's receipt is either both strings or neither. "A peeked" without "A took",
beside "B took", would show B's take landing between A's peek and A's take.
"""
import json, re, sys, time, uuid
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, "/tests"); sys.path.insert(0, "/if")
from pathlib import Path
from chain_llm import fund, records
from f1r3fly.crypto import PrivateKey
from f1r3fly.par import par_value
from f1r3fly.util import create_deploy_data

rounds = int(sys.argv[1])
keys = {"A": PrivateKey.generate(), "B": PrivateKey.generate()}
env = dict(re.findall(r"^(\w+)=(\S+)$", Path("/upstream/.env").read_text(), re.MULTILINE))
Path("/tmp/payer.key").write_text(env["VALIDATOR4_PRIVATE_KEY"])
fund.AMOUNT, fund.MINIMUM_BALANCE = 10**10, 10**9
for key in keys.values():
    sys.argv = ["fund", "--from-key-file", "/tmp/payer.key", "--to-public-key", key.get_public_key().to_hex(),
                "--node-grpc-address", "127.0.0.1:41411", "--observer-grpc-address", "127.0.0.1:41451"]
    fund.main()

A = ('new reply(`rho:system:deployId`), count in { contract count(@n, done) = { if (n < 300) { count!(n + 1, *done) } '
     'else { done!(n) } } | for (@_ <<- %s) { reply!("A peeked") | new done in { count!(0, *done) | '
     'for (@_ <- done) { for (@_ <- %s) { reply!("A took") } } } } }')
B = 'new reply(`rho:system:deployId`) in { for (@_ <- %s) { reply!("B took") } }'


def run(who, port, term):
    """Sends one deploy and returns what it stored at its deploy ID in the block its finalized status names."""
    with records.connect(f"127.0.0.1:{port}") as c:
        price, limit = c.resolve_deploy_phlo(None, 3_000_000)
        d = create_deploy_data(keys[who], term, price, limit, c.show_blocks(1)[0].blockNumber,
                               timestamp_millis=int(time.time() * 1000), shard_id=records.SHARD_ID)
        i = c.send_deploy(d)
        block = records.wait_finalized(c, i, 300)
        e = [e for e in c.show_block(block).deploys if e.sig == i][0]
        height = [b.blockNumber for b in c.show_blocks(80) if b.blockHash == block]
        time.sleep(4)
        data = c.get_data_at_deploy_id(i, block_hash=block)
        return dict(block=block[:16], height=height[0] if height else None, errored=e.errored, phlo=e.cost,
                    stored=sorted(str(par_value(p)) for p in data.par) if data is not None else [])


for number in range(rounds):
    name = '@["peek_then_take_probe", "%s"]' % uuid.uuid4().hex
    placed = run("B", 41411, name + "!(1)")
    b_port = 41411 if number % 2 == 0 else 41421
    with ThreadPoolExecutor(2) as pool:
        a = pool.submit(run, "A", 41411, A % (name, name))
        b = pool.submit(run, "B", b_port, B % name)
        row = dict(round=number + 1, b_queue=1 if b_port == 41411 else 2, placed_at=placed["height"], placed_block=placed["block"], A=a.result(), B=b.result())
    if row["A"]["errored"] or row["B"]["errored"] or placed["errored"]:
        row["reading"] = "a deploy errored; no reading"
        print(json.dumps(row), flush=True)
        continue
    between = row["A"]["stored"] == ["A peeked"] and row["B"]["stored"] == ["B took"]
    row["reading"] = ("B TOOK BETWEEN A's PEEK AND TAKE" if between else
                      "A ran whole, B found nothing" if row["A"]["stored"] == ["A peeked", "A took"] and not row["B"]["stored"] else
                      "B took, A found nothing" if row["B"]["stored"] == ["B took"] and not row["A"]["stored"] else "other")
    print(json.dumps(row), flush=True)
