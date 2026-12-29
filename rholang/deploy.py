"""Submit one test command inside the if-iter image. Only the probe invokes this."""
import hashlib
import json
from pathlib import Path
import re
import sys
import time

from .protocol import Event, install

QUEUES = {1: "127.0.0.1:41411", 2: "127.0.0.1:41421", 3: "127.0.0.1:41431"}
OBSERVER = "127.0.0.1:41451"


def source(run, event):
    return install(run) if event is None else event.term(run)


def digest(term):
    return hashlib.sha256(term.encode()).hexdigest()


def observed(observer, deploy_id, block_hash, signer, validator, decode):
    """Require a unique, successful deploy in the block named by its own status."""
    block = observer.show_block(block_hash)
    if block.blockInfo.blockHash != block_hash:
        raise RuntimeError("observer returned the wrong block")
    if block.blockInfo.sender != validator:
        raise RuntimeError("deploy settled on a different validator than the selected test queue")
    matches = [d for d in block.deploys if d.sig == deploy_id]
    if len(matches) != 1 or matches[0].errored or matches[0].systemDeployError or matches[0].deployer != signer:
        raise RuntimeError("observer could not confirm the signed deploy in its finalized block")
    data = observer.get_data_at_deploy_id(deploy_id, block_hash=block_hash)
    if data is None or not data.par:
        return None  # the observer may still be catching up
    if len(data.par) != 1:
        raise RuntimeError("expected exactly one receipt")
    return decode(data.par[0])


def wait_receipt(observer, deploy_id, block, signer, validator, decode):
    """Poll only the finalized block. An empty read never warrants resubmission."""
    deadline = time.monotonic() + 30
    while True:
        receipt = observed(observer, deploy_id, block, signer, validator, decode)
        if receipt is not None:
            return receipt
        if time.monotonic() >= deadline:
            raise TimeoutError(f"no receipt for {deploy_id} at finalized block {block} after 30 s. "
                               "Possible stranded cell or incomplete read. Stop and retain the deploy ID.")
        time.sleep(2)


def render(request):
    """Reconstruct the submitted term and compare before any node operation."""
    if request.get("role"):
        if request.get("recover"):
            from .recover import Call, install as bound_install
        elif request.get("learn"):
            from .learn import Call, install as bound_install
        elif request.get("gslt"):
            from .gslt import Call, install as bound_install
        elif request.get("turns"):
            from .turns import Call, install as bound_install
        elif request.get("revisions"):
            from .revisions import Change as Call, install as bound_install
        else:
            from .bound import Call, install as bound_install
        event = None if request["event"] is None else Call(**request["event"])
        term = (bound_install(request["run"], request["keys"]) if event is None
                else event.term(request["run"], request["uri"]))
    elif request.get("staged"):
        from .staged import Command, term as staged_term
        event = None if request["event"] is None else Command(**request["event"])
        term = staged_term(request["run"], event)
    else:
        event = None if request["event"] is None else Event(**request["event"])
        term = source(request["run"], event)
    expected = request.get("expected_term")
    if expected is not None and digest(term) != expected:
        raise ValueError(f"term mismatch before submission: expected {expected}, rendered {digest(term)}")
    return term


def main():
    # Same image, public development keys and pinned Python client as failure_tests.
    sys.path.insert(0, "/tests")
    from in_image import key_pair
    from chain_llm import records
    from f1r3fly.crypto import PrivateKey
    from f1r3fly.par import par_value
    from f1r3fly.util import create_deploy_data

    request = json.load(sys.stdin)
    term = render(request)
    queue = request["queue"]
    env = Path("/upstream/.env").read_text()
    validators = dict(re.findall(r"^VALIDATOR([123])_PUBLIC_KEY=(\S+)$", env, re.MULTILINE))
    validator = validators[str(queue)]
    first, second, first_pub, second_pub = key_pair()
    private, signer = (second, second_pub) if request["foreign"] else (first, first_pub)
    if request.get("role"):
        role = request["role"]
        if role == "owner":
            private = Path("/fixture/owner.key").read_text().strip()
            signer = PrivateKey.from_hex(private).get_public_key().to_hex()
        elif role == "helper":
            private, signer = second, second_pub
        if signer != request["keys"][role]:
            raise ValueError("fixture signer mismatch")
    started = time.monotonic()
    with records.connect(QUEUES[queue]) as client:
        price, limit = client.resolve_deploy_phlo(None, 1_000_000)
        height = client.show_blocks(1)[0].blockNumber
        deploy = create_deploy_data(PrivateKey.from_hex(private), term, price, limit,
                                    height, shard_id=records.SHARD_ID)
        deploy_id = client.send_deploy(deploy)
        print(f"submitted {deploy_id} via test queue {queue}", file=sys.stderr, flush=True)
        block = records.wait_finalized(client, deploy_id, 240)
    with records.connect(OBSERVER) as observer:
        if not block or records.wait_finalized(observer, deploy_id, 45) != block:
            raise RuntimeError("observer did not confirm the same finalized deploy block")
        receipt = wait_receipt(observer, deploy_id, block, signer, validator, par_value)

    print(json.dumps({"deploy": deploy_id, "signer": signer, "block": block,
                      "term_sha256": digest(term), "queue": queue, "validator": validator, "status": "finalized",
                      "receipt": receipt, "ms": round((time.monotonic() - started) * 1000)}))


if __name__ == "__main__":
    main()
