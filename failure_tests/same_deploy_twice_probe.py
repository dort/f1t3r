"""What does the shard do with one signed deploy sent to two deploy queues?

Runs inside the if-iter image against the test shard:

    docker run --rm --network host -u 1000 -e HOME=/tmp --entrypoint python \\
        -v "$PWD/failure_tests:/tests:ro" -v "$PWD/../if/chain_llm:/if/chain_llm:ro" \\
        -v "$PWD/test_shard/upstream/docker:/upstream:ro" if-iter -B /tests/same_deploy_twice_probe.py

With a key of its own it signs one deploy that sends one value on a public name, and sends those same
bytes (one signature, so one deploy ID) to deploy queue 1 and to deploy queue 2. After the deploy is
finalized, a reader deploy takes values from the name one at a time and stores at its deploy ID how
many it could take ("ran", then "one", then "two"). The question is whether the term ran once or twice.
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
name = '@["same_deploy_twice_probe", "%s"]' % uuid.uuid4().hex

with records.connect("127.0.0.1:41411") as one, records.connect("127.0.0.1:41421") as two:
    price, limit = one.resolve_deploy_phlo(None, 2_000_000)
    signed = create_deploy_data(key, name + "!(1)", price, limit, one.show_blocks(1)[0].blockNumber,
                                timestamp_millis=int(time.time() * 1000), shard_id=records.SHARD_ID)
    sent = {}
    for label, client in (("queue 1", one), ("queue 2", two)):
        try:
            sent[label] = "accepted, deploy " + client.send_deploy(signed)[:16]
        except Exception as error:
            sent[label] = f"{type(error).__name__}: {re.sub(r'\\s+', ' ', str(error))[:200]}"
    print(json.dumps(dict(sent=sent)), flush=True)
    full = signed.sig.hex() if hasattr(signed, "sig") else None
    block = records.wait_finalized(one, full, 300)
    time.sleep(40)   # room for a second inclusion, if there is one, to be finalized too
    final = one.last_finalized_block().blockInfo.blockNumber
    entries = [dict(height=info.blockNumber, block=info.blockHash[:16], errored=e.errored, phlo=e.cost,
                    is_finalized=one.is_finalized(info.blockHash))
               for info in one.show_blocks(60) for e in one.show_block(info.blockHash).deploys if e.sig == full]
    print(json.dumps(dict(verdict_block=block[:16], last_finalized=final, block_entries=entries)), flush=True)
    reader = create_deploy_data(
        key, 'new reply(`rho:system:deployId`) in { reply!("ran") | for (@_ <- %s) { reply!("one") | '
             'for (@_ <- %s) { reply!("two") } } }' % (name, name),
        price, limit, one.show_blocks(1)[0].blockNumber, timestamp_millis=int(time.time() * 1000),
        shard_id=records.SHARD_ID)
    i = one.send_deploy(reader)
    where = records.wait_finalized(one, i, 300)
    time.sleep(4)
    data = one.get_data_at_deploy_id(i, block_hash=where)
    print(json.dumps(dict(reader_block=where[:16], stored=sorted(str(par_value(p)) for p in data.par))), flush=True)
