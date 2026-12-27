"""Host side of rholang/activation_race.py, the part that runs inside the first project's `if-iter` image.

Three uses, chosen by the first argument:

    keys      creates two new keys, for the owner and the runner, in /fixture, funds their accounts from the
              first development key with the first project's own chain_llm.fund, and prints the four public
              keys by role (agent and helper are the two public development keys of failure_tests/in_image.py)
    submit    reads {"term", "role", "queue", "send_at"} from standard input, signs the term with that role's
              key, sends it to that test queue at the wall-clock time send_at, and then asks all three
              validators' queues and the observer about that deploy, with activation_race.observe, until
              each reports it finalized with its receipt or 300 s have passed. Prints {"queue", "deploy",
              "views"}; a reader that is still pending, or failed to answer, is left as it last answered.
              The deploy ID is appended to /fixture/sent.jsonl as "prepared" before the deploy is sent
              and as "accepted" when the queue has answered.
    read ID   asks the four readers about a deploy that was sent earlier, in the same way
"""
import json
import sys
import time
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, "/tests")
sys.path.insert(0, "/if")
sys.path.insert(0, "/probe")

READERS = {"validator1": "127.0.0.1:41411", "validator2": "127.0.0.1:41421", "validator3": "127.0.0.1:41431",
           "observer": "127.0.0.1:41451"}
FIXTURE = Path("/fixture")


def role_key(role):
    from in_image import key_pair
    from f1r3fly.crypto import PrivateKey
    first, second = key_pair()[:2]
    private = {"agent": first, "helper": second}.get(role) or (FIXTURE / f"{role}.key").read_text().strip()
    return PrivateKey.from_hex(private)


def keys():
    from in_image import key_pair
    from f1r3fly.crypto import PrivateKey
    from chain_llm import fund
    # The second development key pays. Each role key gets 10**12, a thousand times what the longest
    # scenario has cost; the first project's default of 10**15 per key emptied the first development key
    # on the test shard after some forty runs.
    (FIXTURE / "payer.key").write_text(key_pair()[1])
    fund.AMOUNT, fund.MINIMUM_BALANCE = 10**12, 10**11
    public = {}
    for role in ("owner", "runner"):
        key = PrivateKey.generate()
        (FIXTURE / f"{role}.key").write_text(key.to_hex())
        public[role] = key.get_public_key().to_hex()
    sys.argv = ["fund", "--from-key-file", str(FIXTURE / "payer.key"), "--to-public-key", public["owner"],
                "--to-public-key", public["runner"], "--node-grpc-address", READERS["validator1"],
                "--observer-grpc-address", READERS["observer"]]
    with redirect_stdout(sys.stderr):
        fund.main()
    for role in ("agent", "helper"):
        public[role] = role_key(role).get_public_key().to_hex()
    print(json.dumps(public))


def watch(deploy_id):
    """Asks all four readers about one deploy until each reports it finalized with a receipt, or 300 s pass."""
    from chain_llm import records
    from f1r3fly.par import par_value
    from f1r3fly.pb import DeployServiceCommon_pb2 as pb
    from rholang.activation_race import observe

    states = {getattr(pb, name): name for name in dir(pb) if name.startswith("DEPLOY_STATE_")}
    views, deadline = {}, time.monotonic() + 300
    while True:
        for reader, address in READERS.items():
            done = views.get(reader, {})
            if done.get("state") == "DEPLOY_STATE_FINALIZED" and done.get("receipts"):
                continue
            try:
                with records.connect(address) as client:
                    views[reader] = observe(client, deploy_id, states, par_value)
            except Exception as error:  # kept as that reader's answer, and asked again
                views[reader] = {"deploy": deploy_id, "state": f"NOT READ: {type(error).__name__}: {str(error)[:160]}"}
        settled = all(v.get("state") == "DEPLOY_STATE_FINALIZED" and v.get("receipts") for v in views.values())
        if settled or time.monotonic() > deadline:
            return views
        time.sleep(2)


def journal(stage, request, deploy_id):
    with open(FIXTURE / "sent.jsonl", "a") as sent:
        sent.write(json.dumps({"stage": stage, "batch": request.get("batch"), "queue": request["queue"],
                               "role": request["role"], "deploy": deploy_id, "at": time.time()}) + "\n")


def submit():
    from chain_llm import records
    from f1r3fly.util import create_deploy_data

    request = json.load(sys.stdin)
    with records.connect(READERS[f"validator{request['queue']}"]) as client:
        price, limit = client.resolve_deploy_phlo(None, 20_000_000)
        height = client.show_blocks(1)[0].blockNumber
        # The node derives a deploy's private names from its signer, timestamp and valid-after block, and
        # removes a rejected deploy for good if another deploy in scope has the same three values. Two
        # deploys of one signer in one batch are built in the same millisecond often enough for that to
        # happen, so the queue number is made part of the timestamp.
        stamp = int(time.time() * 1000) // 8 * 8 + request["queue"]
        deploy = create_deploy_data(role_key(request["role"]), request["term"], price, limit, height,
                                    timestamp_millis=stamp, shard_id=records.SHARD_ID)
        # The ID is the deploy's signature, known before sending. "prepared" is written before the send and
        # "accepted" after the queue's answer. A prepared ID alone proves neither acceptance nor loss.
        deploy_id = deploy.sig.hex()
        journal("prepared", request, deploy_id)
        time.sleep(max(0, request["send_at"] - time.time()))
        answered = client.send_deploy(deploy)
    if answered != deploy_id:
        raise RuntimeError(f"queue answered {answered} for deploy {deploy_id}")
    journal("accepted", request, deploy_id)
    print(json.dumps({"queue": request["queue"], "deploy": deploy_id, "views": watch(deploy_id)}))


def read():
    print(json.dumps({"deploy": sys.argv[2], "views": watch(sys.argv[2])}))


if __name__ == "__main__":
    {"keys": keys, "submit": submit, "read": read}[sys.argv[1]]()
