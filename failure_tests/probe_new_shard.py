"""Check move hazards and attempt identity against dort/if 8b72666 with synthetic records.

Use only local doubles for the observer, signing and the provider. Passing
reproduces the old behaviour, including the loss under a copied cursor.
"""
import argparse
import base64
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock

from probe_held_restart import load, modules
from probe_provider_restart import finalized_successor


def reader(records, bridge, root, *, cursor, highest):
    root.mkdir()
    if cursor:
        (root / "next_height").write_text("101")
    if highest:
        (root / "highest_block_seen").write_text("100")
    # One finalized new-chain request at 61, with no pending responses.
    node = Mock()
    finalized_successor(records, node, records.request_record("fixture", 2, b"{}"))
    instance = bridge.Bridge.__new__(bridge.Bridge)
    instance.__dict__.update(state=root, client=node, start_height=1, public_key="bridge",
                             iter_public_key="iter", owner_public_key="owner",
                             highest_block=bridge.HighestBlockSeen(root / "highest_block_seen"),
                             incomplete_read_reported=None, requests={}, answered=set(),
                             unresolved=set(), read_from={})
    instance.chain = instance.reader_from_saved_height()
    seen = []

    def observe(writer, request):
        seen.append(writer)
        instance.answered.add(writer)

    instance.answer = observe
    with redirect_stderr(StringIO()):
        instance.serve_new_records()
    early = seen.copy()
    node.last_finalized_block.return_value = node.show_block(f"{100:064x}")
    instance.serve_new_records()
    return early, seen


def replay(records, bridge, root):
    original = root / "original"
    (original / "calls").mkdir(parents=True)
    before = copytree(original, root / "before")
    request = records.request_record("fixture", 2, b"{}")

    def recover(directory):
        posts = []

        def accept(path, digest, writer, session, attempt, body):
            posts.append((writer, session, attempt, body))
            saved = dict(json.loads(path.read_text()), state="answered", status=200, response="e30=")
            path.write_text(json.dumps(saved))
            return saved

        worker = bridge.Bridge.__new__(bridge.Bridge)
        worker.state, worker.call_provider = directory, accept
        worker.allowance_file = directory / "allowance.json"
        worker.allowance = (json.loads(worker.allowance_file.read_text()) if worker.allowance_file.exists()
                            else {"sequence": 1})
        reply, _ = worker.response_for("02", request)
        assert reply == records.response_record("02", "fixture", 2, "answered", 200, b"{}")
        return posts

    expected = [("02", "fixture", 2, b"{}")]
    assert recover(original) == expected
    after = copytree(original, root / "after")
    assert recover(after) == []
    assert recover(before) == expected


def attempt_identity(records, bridge, root):
    """Compare one fixed route with the bridge's durable claim, below the scan and hold gates."""
    worker = bridge.Bridge.__new__(bridge.Bridge)
    worker.state = root / "identity"
    (worker.state / "calls").mkdir(parents=True)
    worker.allowance_file = worker.state / "allowance.json"
    worker.allowance = {"sequence": 0}
    accepted = []

    def accept(path, digest, writer, session, attempt, body):
        accepted.append((writer, session, attempt, body, digest))
        answer = base64.b64encode(json.dumps(len(accepted)).encode()).decode()
        saved = dict(json.loads(path.read_text()), state="answered", status=200, response=answer)
        path.write_text(json.dumps(saved))
        return saved

    worker.call_provider = accept

    def observe(writer, attempt, body):
        request = records.request_record("fixture", attempt, body)
        response, sequence = worker.response_for(writer, request)
        assert response["request"] == writer and response["attempt"] == attempt
        if response["outcome"] == "answered":
            assert json.loads(base64.b64decode(response["body"])) == sequence
        return response["outcome"], sequence, [row[:4] for row in accepted]

    first = [("01", "fixture", 1, b"{}")]
    both = [*first, ("03", "fixture", 2, b"{}")]
    assert observe("01", 1, b"{}") == ("answered", 1, first)
    assert observe("02", 1, b"{}") == ("answered", 1, first)
    assert observe("03", 2, b"{}") == ("answered", 2, both)
    assert observe("04", 2, b"{ }") == ("rejected", 2, both)
    assert accepted[0][-1] == accepted[1][-1]


def transcript(checkout, records):
    printer = load("transcript", checkout / "chain_llm/transcript.py")
    attempts = {}
    for index, window in enumerate((["first", "retained"], ["retained", "last"]), 1):
        messages = [dict(role="user", content=text) for text in window]
        request = records.request_record("fixture", index, json.dumps(dict(messages=messages)).encode())
        attempts[index] = (str(index), request, [])
    output = StringIO()
    with redirect_stdout(output):
        printer.print_session("fixture", attempts, SimpleNamespace(full=True, system=True, reasoning=True))
    assert output.getvalue().count("to the model: retained") == 2


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--if-checkout", type=Path, default=Path(__file__).resolve().parents[2] / "if")
    checkout = parser.parse_args().if_checkout.resolve()
    records, bridge = modules(checkout)
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        for cursor in (False, True):
            for highest in (False, True):
                early, later = reader(records, bridge, root / f"{cursor}-{highest}", cursor=cursor, highest=highest)
                assert early == ([] if cursor or highest else ["02"])
                assert later == ([] if cursor else ["02"])
                print(f"copied cursor={cursor} highest={highest} observed at 61={early} through 100={later}")
        replay(records, bridge, root)
        print("one acceptance with saved answer, two after restoring the earlier copy")
        attempt_identity(records, bridge, root)
        print("one digest across two attempts, one acceptance each, changed bytes on reuse rejected")
    transcript(checkout, records)
    print("one retained input printed twice across a trim")
