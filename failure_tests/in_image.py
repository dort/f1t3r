"""The parts of the chain-level failure tests that need the first project's Python libraries.

chain_failure_tests.py runs this file inside the first project's `if-iter`
image, with the first project's checkout mounted at /if, the test shard's
upstream files at /upstream and the run's work directory at /work.

    keys                      writes /work/iter.key, /work/bridge.key and a new /work/owner.key, funds the
                              owner's account from iter's, and prints the three public keys
    height                    prints the newest block number seen by the observer
    records --from-height N   prints the request and response records finalized since block N
    call --step ID            makes one model call for step ID through the chain, the way iter does
    owner-record WORDS...     stores a record signed with the owner's key, as shard/supersede.sh
                              ("supersede REQUEST") and shard/resolve-tool-call.sh ("tool-call REQUEST CALL
                              START ran|did-not-run") do

`call` runs iter's own `utils.chat_completion` in the current directory, so
that directory's chain_pending.json is the stored attempt. After an answer it
releases the stored attempt, which stands for iter saving what the answer led
to. Before the call it drops a stored attempt that the owner has superseded,
as iter's loop does while it waits. It prints one JSON line: {"result": "answered", "content": ...} or
{"result": "error", ...}.
"""
import argparse
import base64
import hashlib
import json
import os
import re
import sys
import uuid
from pathlib import Path

sys.path.insert(0, "/if")
sys.path.insert(0, "/if/iter")

STEP = re.compile(r"failure-test-step:([A-Za-z0-9-]+)")
UPSTREAM = Path("/upstream")
WORK = Path("/work")


def key_pair():
    from f1r3fly.crypto import PrivateKey
    env = dict(re.findall(r"^(\w+)=(\S+)$", (UPSTREAM / ".env").read_text(), re.MULTILINE))
    iter_key = (UPSTREAM / "resources" / "keys.txt").read_text().split()[1].split(",")[1]
    bridge_key = env["VALIDATOR4_PRIVATE_KEY"]
    public = lambda key: PrivateKey.from_hex(key).get_public_key().to_hex()  # noqa: E731
    return iter_key, bridge_key, public(iter_key), public(bridge_key)


def keys(arguments):
    iter_key, bridge_key, iter_public, bridge_public = key_pair()
    (WORK / "iter.key").write_text(iter_key)
    (WORK / "bridge.key").write_text(bridge_key)
    # The owner's key is new in every run, as the real one is new on the real shard: its account has no funds
    # until they are transferred, with the first project's own command.
    from contextlib import redirect_stdout
    from f1r3fly.crypto import PrivateKey
    from chain_llm import fund
    owner = PrivateKey.generate()
    (WORK / "owner.key").write_text(owner.to_hex())
    owner_public = owner.get_public_key().to_hex()
    # Paid from the second development key (the bridge's here), 10**12 for the owner's few records. The first
    # project's default of 10**15 per account emptied the first development key on the test shard.
    fund.AMOUNT, fund.MINIMUM_BALANCE = 10**12, 10**11
    sys.argv = ["fund", "--from-key-file", str(WORK / "bridge.key"), "--to-public-key", owner_public,
                "--node-grpc-address", arguments.node, "--observer-grpc-address", arguments.observer]
    with redirect_stdout(sys.stderr):
        fund.main()
    print(json.dumps({"iter": iter_public, "bridge": bridge_public, "owner": owner_public}))


def height(arguments):
    from chain_llm import records
    print(records.connect(arguments.observer).show_blocks(1)[0].blockNumber)


def user_marks(body):
    try:
        messages = json.loads(body).get("messages", [])
    except ValueError:
        return []
    return [mark for message in messages if isinstance(message, dict) and message.get("role") == "user"
            for mark in re.findall(r"HELD-INPUT-\d+", str(message.get("content")))]


def list_records(arguments):
    from chain_llm import records
    _, _, iter_public, bridge_public = key_pair()
    signers = {iter_public: "iter", arguments.owner_public_key: "owner"}
    found = records.FinalizedRecords(records.connect(arguments.observer), [iter_public, bridge_public,
                                                                           arguments.owner_public_key],
                                     arguments.from_height).poll()
    out = []
    for deploy_id, signer, record in found:
        if signer == iter_public and record.get("kind") == "request":
            body = base64.b64decode(record["body"])
            step = STEP.search(body.decode("utf-8", "replace"))
            out.append({"kind": "request", "deploy_id": deploy_id, "session": record["session"],
                        "attempt": record["attempt"], "step": step.group(1) if step else None,
                        "body_sha256": hashlib.sha256(body).hexdigest(),
                        # Marks of the scenario that types a message during a hold, in the user messages of
                        # this request only. The shipped transformation transcript_to_context.py also copies
                        # the last transcript lines into the system message, so a recent message is in the
                        # body a second time by design; that copy is not counted.
                        "held_input": user_marks(body)})
        elif signer in signers and record.get("kind") == "supersede":
            out.append({"kind": "supersede", "deploy_id": deploy_id, "request": record["request"],
                        "reason": record["reason"], "signer": signers[signer]})
        elif signer == bridge_public and record.get("kind") == "release":
            out.append({"kind": "release", "deploy_id": deploy_id, "request": record["request"],
                        "supersede": record["supersede"], "decision": record["decision"], "rule": record["rule"]})
        elif signer == bridge_public and record.get("kind") == "response":
            out.append({"kind": "response", "deploy_id": deploy_id, "request": record["request"],
                        "outcome": record["outcome"],
                        "status": record["status"],
                        "body": base64.b64decode(record["body"]).decode("utf-8", "replace")})
    print(json.dumps(out))


def call(arguments):
    import utils
    client = utils.create_client(uuid.uuid4().hex[:8])  # iter also starts a new session in each new process
    if os.path.exists(utils.CHAIN_PENDING_FILE) and utils.owner_release_watch(client)[1]():
        utils.release_attempt()
    try:
        response, _ = utils.chat_completion(
            client, tool_choice="none",
            messages=[{"role": "user", "content": f"failure-test-step:{arguments.step}"}])
    except BaseException as error:  # the outcome is reported to the test, whatever it is
        print(json.dumps({"result": "error", "type": type(error).__name__, "message": str(error)[:500],
                          "pending_file_kept": os.path.exists(utils.CHAIN_PENDING_FILE)}), flush=True)
        return 1
    if arguments.stop_before_save:
        # Stops the process the way a power cut would, at one exact point: the answer has been read from the
        # chain and nothing has been done with it yet.
        os._exit(9)
    utils.release_attempt()
    print(json.dumps({"result": "answered", "content": response.choices[0].message.content}), flush=True)
    return 0


def store_owner_record(arguments):
    from f1r3fly.crypto import PrivateKey
    from chain_llm import owner_record, records
    _, _, iter_public, _ = key_pair()
    deploy_id = owner_record.store(records.connect(arguments.node), PrivateKey.from_hex((WORK / "owner.key").read_text()),
                                   iter_public, WORK / "owner-records", *arguments.words)
    print(json.dumps({"result": "stored", "deploy_id": deploy_id}), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--observer", default="127.0.0.1:41451")
    parser.add_argument("--node", default="127.0.0.1:41411", help="deploy queue that receives the owner's deploys")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("keys").set_defaults(run=keys)
    commands.add_parser("height").set_defaults(run=height)
    listing = commands.add_parser("records")
    listing.add_argument("--from-height", type=int, required=True)
    listing.add_argument("--owner-public-key", required=True)
    listing.set_defaults(run=list_records)
    calling = commands.add_parser("call")
    calling.add_argument("--step", required=True)
    calling.add_argument("--stop-before-save", action="store_true")
    calling.set_defaults(run=call)
    owner = commands.add_parser("owner-record")
    owner.add_argument("words", nargs="+")
    owner.set_defaults(run=store_owner_record)
    arguments = parser.parse_args()
    return arguments.run(arguments)


if __name__ == "__main__":
    sys.exit(main())
