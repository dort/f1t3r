"""What does a client see when it submits through the deploy queue of a validator that is not bonded?

Runs inside the if-iter image against the test shard, while the validator behind queue 3 is running and
unbonded (it was unbonded in a rehearsal on 2026-12-29; on a freshly started test shard it is bonded and
this probe shows nothing):

    docker run --rm --network host -u 1000 -e HOME=/tmp --entrypoint python \\
        -v "$PWD/failure_tests:/tests:ro" -v "$PWD/../if/chain_llm:/if/chain_llm:ro" \\
        -v "$PWD/test_shard/upstream/docker:/upstream:ro" if-iter -B /tests/unbonded_queue_probe.py

It makes a key of its own, funds it through queue 1, and sends one deploy that stores a string at its
deploy ID through queue 3 and, as a control, one through queue 2. For three minutes it prints what each
queue and the observer report for both.
"""
import json, re, sys, time, urllib.request
sys.path.insert(0, "/tests"); sys.path.insert(0, "/if")
from pathlib import Path
from chain_llm import fund, records
from f1r3fly.client import DeployAdmissionRefused
from f1r3fly.crypto import PrivateKey
from f1r3fly.util import create_deploy_data

key = PrivateKey.generate()
env = dict(re.findall(r"^(\w+)=(\S+)$", Path("/upstream/.env").read_text(), re.MULTILINE))
Path("/tmp/payer.key").write_text(env["VALIDATOR4_PRIVATE_KEY"])
fund.AMOUNT, fund.MINIMUM_BALANCE = 10**10, 10**9
sys.argv = ["fund", "--from-key-file", "/tmp/payer.key", "--to-public-key", key.get_public_key().to_hex(),
            "--node-grpc-address", "127.0.0.1:41411", "--observer-grpc-address", "127.0.0.1:41451"]
fund.main()
TERM = 'new reply(`rho:system:deployId`) in { reply!("through queue %d") }'
sent = {}
for queue in (3, 2):
    with records.connect(f"127.0.0.1:414{queue}1") as c:
        price, limit = c.resolve_deploy_phlo(None, 1_000_000)
        height = c.show_blocks(1)[0].blockNumber
        d = create_deploy_data(key, TERM % queue, price, limit, height, timestamp_millis=int(time.time() * 1000) + queue,
                               shard_id=records.SHARD_ID)
        # The ID is the deploy's signature and is known before sending. Three outcomes are kept apart: an
        # answer from the queue (accepted), an explicit refusal of admission, and anything else, after which
        # it is not known whether the queue took the deploy, so it is polled like an accepted one.
        prepared = d.sig.hex()
        try:
            c.send_deploy(d)
            outcome = "accepted"
        except DeployAdmissionRefused as error:
            outcome = f"refused at admission: {str(error)[:400]}"
        except Exception as error:
            outcome = f"unknown, {type(error).__name__}: {str(error)[:200]}"
        if not outcome.startswith("refused"):
            sent[queue] = prepared
        print(json.dumps({"queue": queue, "deploy": prepared[:16], "outcome": outcome, "node_tip_at_send": height}), flush=True)
start = time.time()
while time.time() - start < 180:
    time.sleep(30)
    row = {"after_s": round(time.time() - start)}
    for queue, deploy in sent.items():
        for name, port in (("own queue", f"414{queue}1"), ("observer", "41451")):
            with records.connect(f"127.0.0.1:{port}") as c:
                status = c.deploy_finalization_status(deploy)
                row[f"q{queue} via {name}"] = [int(status.state), status.latestBlockHash.hex()[:8]]
        try:
            q = json.load(urllib.request.urlopen(f"http://127.0.0.1:414{queue}3/queue/status", timeout=5))
            row[f"q{queue} queue"] = {k: q[k] for k in ("tip", "last_finalized", "waiting", "submitted", "in_block", "finalized", "failed", "expired") if k in q}
        except Exception as error:
            row[f"q{queue} queue"] = type(error).__name__
    print(json.dumps(row), flush=True)
