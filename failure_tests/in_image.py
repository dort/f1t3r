"""The parts of the chain-level failure tests that need the first project's Python libraries.

chain_failure_tests.py runs this file inside the first project's `if-iter`
image, with the first project's checkout mounted at /if, the test shard's
upstream files at /upstream and the run's work directory at /work.

    keys                      writes /work/iter.key and /work/bridge.key and prints both public keys
    height                    prints the newest block number seen by the observer
    records --from-height N   prints the request and response records finalized since block N
    call --step ID            makes one model call for step ID through the chain, the way iter does
    supersede --reason WORD   gives up the stored attempt with a supersede record, as iter does

`call` runs iter's own `utils.chat_completion` in the current directory, so
that directory's chain_pending.json is the stored attempt. After an answer it
releases the stored attempt, which stands for iter saving what the answer led
to. It prints one JSON line: {"result": "answered", "content": ...} or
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
    print(json.dumps({"iter": iter_public, "bridge": bridge_public}))


def height(arguments):
    from chain_llm import records
    print(records.connect(arguments.observer).show_blocks(1)[0].blockNumber)


def list_records(arguments):
    from chain_llm import records
    _, _, iter_public, bridge_public = key_pair()
    found = records.FinalizedRecords(records.connect(arguments.observer), [iter_public, bridge_public],
                                     arguments.from_height).poll()
    out = []
    for deploy_id, signer, record in found:
        if signer == iter_public and record.get("kind") == "request":
            body = base64.b64decode(record["body"])
            step = STEP.search(body.decode("utf-8", "replace"))
            out.append({"kind": "request", "deploy_id": deploy_id, "session": record["session"],
                        "attempt": record["attempt"], "step": step.group(1) if step else None,
                        "body_sha256": hashlib.sha256(body).hexdigest()})
        elif signer == iter_public and record.get("kind") == "supersede":
            out.append({"kind": "supersede", "deploy_id": deploy_id, "request": record["request"],
                        "reason": record["reason"]})
        elif signer == bridge_public and record.get("kind") == "response":
            out.append({"kind": "response", "deploy_id": deploy_id, "request": record["request"],
                        "outcome": record["outcome"],
                        "status": record["status"],
                        "body": base64.b64decode(record["body"]).decode("utf-8", "replace")})
    print(json.dumps(out))


def call(arguments):
    import utils
    client = utils.create_client(uuid.uuid4().hex[:8])  # iter also starts a new session in each new process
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


def supersede(arguments):
    import utils
    utils.supersede_attempt(utils.create_client("unused"), arguments.reason)
    print(json.dumps({"result": "superseded"}), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--observer", default="127.0.0.1:41451")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("keys").set_defaults(run=keys)
    commands.add_parser("height").set_defaults(run=height)
    listing = commands.add_parser("records")
    listing.add_argument("--from-height", type=int, required=True)
    listing.set_defaults(run=list_records)
    calling = commands.add_parser("call")
    calling.add_argument("--step", required=True)
    calling.add_argument("--stop-before-save", action="store_true")
    calling.set_defaults(run=call)
    superseding = commands.add_parser("supersede")
    superseding.add_argument("--reason", required=True)
    superseding.set_defaults(run=supersede)
    arguments = parser.parse_args()
    return arguments.run(arguments)


if __name__ == "__main__":
    sys.exit(main())
