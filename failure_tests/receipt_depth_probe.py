"""How deeply can lists be nested in a receipt before a client can no longer read it?

Runs inside the if-iter image against the test shard:

    docker run --rm --network host -u 1000 -e HOME=/tmp --entrypoint python \\
        -v "$PWD/failure_tests:/tests:ro" -v "$PWD/../if/chain_llm:/if/chain_llm:ro" \\
        -v "$PWD/test_shard/upstream/docker:/upstream:ro" if-iter -B /tests/receipt_depth_probe.py 24 34

For each depth in the range it sends, with a key of its own, one deploy that stores a list nested that
deep at its deploy ID ([[[...["x"]...]]]), waits for it to be finalized, and tries to read the receipt
through deploy queue 1 and through the observer. It prints, for each, whether the reply decodes to exactly
the list that was stored, and the phlo.
"""
import json, re, sys, time
sys.path.insert(0, "/tests"); sys.path.insert(0, "/if")
from pathlib import Path
from chain_llm import fund, records
from f1r3fly.crypto import PrivateKey
from f1r3fly.par import par_value
from f1r3fly.util import create_deploy_data

first, last = int(sys.argv[1]), int(sys.argv[2])
key = PrivateKey.generate()
env = dict(re.findall(r"^(\w+)=(\S+)$", Path("/upstream/.env").read_text(), re.MULTILINE))
Path("/tmp/payer.key").write_text(env["VALIDATOR4_PRIVATE_KEY"])
fund.AMOUNT, fund.MINIMUM_BALANCE = 10**10, 10**9
sys.argv = ["fund", "--from-key-file", "/tmp/payer.key", "--to-public-key", key.get_public_key().to_hex(),
            "--node-grpc-address", "127.0.0.1:41411", "--observer-grpc-address", "127.0.0.1:41451"]
fund.main()
for depth in range(first, last + 1):
    term = 'new reply(`rho:system:deployId`) in { reply!(%s"x"%s) }' % ("[" * depth, "]" * depth)
    row = {"depth": depth}
    with records.connect("127.0.0.1:41411") as c:
        price, limit = c.resolve_deploy_phlo(None, 2_000_000)
        d = create_deploy_data(key, term, price, limit, c.show_blocks(1)[0].blockNumber,
                               timestamp_millis=int(time.time() * 1000), shard_id=records.SHARD_ID)
        try:
            i = c.send_deploy(d)
            block = records.wait_finalized(c, i, 240)
        except Exception as error:
            print(json.dumps(dict(row, not_finalized=f"{type(error).__name__}: {str(error)[:160]}")), flush=True)
            continue
        entry = [(e.errored, e.cost) for e in c.show_block(block).deploys if e.sig == i]
        row.update(errored=entry[0][0], phlo=entry[0][1])
    time.sleep(4)
    for name, port in (("queue 1", "41411"), ("observer", "41451")):
        try:
            with records.connect(f"127.0.0.1:{port}") as c:
                data = c.get_data_at_deploy_id(i, block_hash=block)
            if data is None or not data.par:
                row[name] = "no data"
                continue
            # An exact round trip: one value, which decodes to the list that was stored. (Codex's review:
            # the first version called any nonempty reply a read.)
            expected = "x"
            for _ in range(depth):
                expected = [expected]
            values = [par_value(p) for p in data.par]
            row[name] = "read, equal to what was stored" if values == [expected] else f"read, DIFFERS: {len(values)} value(s)"
        except Exception as error:
            row[name] = f"{type(error).__name__}: {str(error)[:90]}"
    print(json.dumps(row), flush=True)
