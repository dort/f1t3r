"""Check move hazards and attempt identity against dort/if with synthetic records.

Use only local doubles for the observer, signing and the provider. The cursor
checks reproduce the old loss. Use --legacy-trim before dort/if 254864d.
"""
import argparse
import base64
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from itertools import permutations
import json
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from probe_held_restart import load, modules, reference_package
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


def transcript(checkout, records, bridge, *, legacy):
    # Load the reader from the same revision as the printer. Older
    # printers used bare rows, including the first trim comparison.
    path = checkout / "chain_llm/export_records.py"
    with reference_package(checkout, records) as package:
        if path.is_file():
            package.export_records = load("export_records", path)
        printer = load("transcript", checkout / "chain_llm/transcript.py")

    def render(rows):
        if hasattr(printer, "export_records"):
            rows = [dict(row, block=f"{n:064x}", height=n, time=n * 1000)
                    for n, row in enumerate(rows, 1)]
            rows.append(dict(export=package.export_records.VERSION, records=len(rows), from_height=1,
                             tip_height=len(rows) + 1, tip_block="ff" * 32,
                             signers={"iter-key": "iter", "bridge-key": "bridge"}))
        output = StringIO()
        with TemporaryDirectory() as root:
            path = Path(root) / "export.jsonl"
            path.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows))
            args = ["transcript", "--export-file", str(path), "--full", "--system"]
            with patch("sys.argv", args), redirect_stdout(output):
                printer.main()
        return output.getvalue()

    def show(*windows, answer=None, second=None):
        rows = []
        for index, window in enumerate(windows, 1):
            messages = [dict(role="user", content=x) if isinstance(x, str) else x for x in window]
            request = records.request_record("fixture", index, json.dumps(dict(messages=messages)).encode())
            rows.append(dict(deploy_id=str(index), signer="iter", record=request))
            message = {1: answer, 2: second}.get(index)
            if message:
                body = json.dumps({"choices": [{"message": message}]}).encode()
                reply = records.response_record(str(index), "fixture", index, "answered", 200, body)
                rows.append(dict(deploy_id=f"response{index}", signer="bridge", record=reply))
        return render(rows)

    text = show(["first", "retained"], ["retained", "last"])
    copies = text.count("to the model: retained")
    assert copies == (2 if legacy else 1)
    print(f"retained across trim: {copies}")
    if legacy:
        return

    assert "1 earlier message is no longer" in text
    # Drop A, rewrite C to D and append E. B and the final A survive in order.
    text = show("ABCA", "BDAE")
    print("trim and rewrite: copies of B (expect 1)", text.count("to the model: B"),
          "correct removal count (expect 2)", "2 earlier messages are no longer" in text)

    # iter.py annotates the model text before saving the answer with its tool calls.
    answer = dict(role="assistant", content="reading", tool_calls=[
        dict(id="call1", type="function", function=dict(name="read", arguments="{}"))])
    result = dict(role="tool", tool_call_id="call1", content="done")
    saved = dict(answer, content=answer["content"] +
                 "\n[NOT DELIVERED TO ANY CHANNEL. IF THIS WAS INTENDED AS COMMUNICATION, USE send.]")
    plain = show(["start"], ["start", answer, result], answer=answer)
    assert plain.count("model calls read") == 1 and "not seen in any response" not in plain
    text = show(["start"], ["start", saved, result], answer=answer)
    print("annotated echo: calls printed (expect 1)", text.count("model calls read"),
          "unmatched (expect False)", "not seen in any response" in text)

    # One recorded answer can account for at most one of two identical occurrences.
    text = show(["start"], ["start", answer, result], ["start", answer, result, answer], answer=answer)
    print("equal answers: calls printed (expect 2)", text.count("model calls read"),
          "unmatched (expect True)", "not seen in any response" in text)

    # Iter saves reasoning by default, then drops it from older messages.
    # Cross the default cleanup bucket at 70 messages without a trim.
    for field in ("reasoning", "reasoning_content", "reasoning_details"):
        value = [{"text": "thinking"}] if field == "reasoning_details" else "thinking"
        original = dict(answer, **{field: value})
        kept = dict(saved, **{field: value})
        tail = [f"input {n}" for n in range(66)]
        before = ["start", kept, result, *tail]
        after = ["start", saved, result, *tail, "last"]
        control = show(["start"], before, [*before, "last"], answer=original)
        text = show(["start"], before, after, answer=original)
        print(f"cleanup {field}: calls before/after removing the field (expect 1/1)",
              control.count("model calls read"), text.count("model calls read"),
              "unmatched (expect False)", "not seen in any response" in text)

    # A synthetic reordering tests ambiguity when one list is a prefix
    # of the other. Both exact recorded answers are present.
    other = dict(id="call2", type="function", function=dict(name="other", arguments="{}"))
    long = dict(answer, tool_calls=[*answer["tool_calls"], other])
    for first, second in ((answer, long), (long, answer)):
        text = show(["start"], ["start", "more"], ["start", "more", answer, long],
                    answer=first, second=second)
        print("overlapping calls, first response length", len(first["tool_calls"]),
              "read calls printed (expect 2)", text.count("model calls read"),
              "unmatched (expect False)", "not seen in any response" in text)

    # Same attempt, identical bytes, two request IDs. Only the first has
    # a recorded response. The order in an export cannot change its link.
    request = records.request_record("fixture", 1, b'{"messages":[]}')
    body = json.dumps({"choices": [{"message": answer}]}).encode()
    response = records.response_record("aa", "fixture", 1, "answered", 200, body)
    for order in (("aa", "bb"), ("bb", "aa")):
        rows = [dict(deploy_id=key, signer="iter", record=request) for key in order]
        rows.append(dict(deploy_id="cc", signer="bridge", record=response))
        text = render(rows)
        visible = [key for key in order if f"request {key}" in text]
        print("one attempt", order, "visible requests (expect both)", visible,
              "response to aa visible (expect True)", "response cc" in text)
        if len(visible) == 2:
            sections = text.split("--- attempt 1 · request ")[1:]
            assert [section[:2] for section in sections if "response cc" in section] == ["aa"]
            assert text.count("[no response record]") == 1
            assert "1 attempt in this session, 2 request records" in text
        if hasattr(printer, "export_records"):
            assert "3 records from block 1 to the last finalized block 4" in text
            assert "response cc · block 3 · 1970-01-01 00:00:03 UTC" in text

    if hasattr(printer, "export_records"):
        # A complete archive can carry a response naming the right
        # deploy but a different attempt. Check attribution separately.
        for field, changed in (("session", "elsewhere"), ("attempt", 2)):
            text = render([dict(deploy_id="aa", signer="iter", record=request),
                           dict(deploy_id="cc", signer="bridge", record=dict(response, **{field: changed}))])
            print(f"mismatched {field} attributed to fixture attempt 1:",
                  "model calls read" in text and "cost reported in its 1 response record" in text)

    # Two responses need not imply two charges. Restoring an earlier
    # journal can also produce the same export with two actual calls.
    payload = json.dumps({"choices": [{"message": answer}], "usage": {"cost": 0.003}}).encode()

    if hasattr(printer, "same_attempt"):
        # Two conflicts beside a valid response must neither hide it
        # nor contribute a second answer, echo match or cost.
        first = dict(deploy_id="aa", signer="iter", record=request)
        reply = records.response_record("aa", "fixture", 1, "answered", 200, payload)
        rows = [dict(deploy_id=key, signer="bridge", record=record) for key, record in (
            ("bb", dict(reply, session="elsewhere")), ("cc", reply), ("dd", dict(reply, attempt=2)))]
        later = records.request_record("fixture", 2, json.dumps(dict(messages=[answer, result])).encode())
        echo = dict(deploy_id="ee", signer="iter", record=later)
        for order in permutations(rows):
            text = render([first, *order, echo])
            assert "2 response records disagree" in text and "1 response record: $0.003000" in text
            assert text.count("model calls read") == 1 and "not seen in any response" not in text

        # A JSON boolean compares equal to one in Python. Two absent
        # fields can also compare equal without identifying an attempt.
        for attempt in (True, 1.0, "1", None, -1, [1], {}):
            text = render([first, dict(rows[1], record=dict(reply, attempt=attempt)), echo])
            print(f"response attempt {attempt!r} counted against integer 1:", "$0.003000" in text,
                  "explains echo:", "not seen in any response" not in text)
            if hasattr(package, "identity"):
                assert "1 response record disagrees" in text and "$0.003000" not in text
                assert "not seen in any response" in text
        for field in ("session", "attempt"):
            pair = [dict(row, record={k: v for k, v in row["record"].items() if k != field})
                    for row in (first, rows[1])]
            text = render(pair)
            print(f"both missing {field}, response counted:", "$0.003000" in text)
            if hasattr(package, "identity"):
                assert "1 request record has no well-formed session and attempt" in text
                assert "$0.003000" not in text and "--- attempt" not in text

    def charged(rewind, *, timeout=None):
        posts = []  # (request ID, cost in thousandths of a dollar)
        rows = []

        def accept(path, digest, writer, session, attempt, body):
            if attempt == 2:
                if timeout == "after":
                    posts.append((writer, 5))
                saved = dict(json.loads(path.read_text()), state="unknown")
                path.write_text(json.dumps(saved))
                return saved
            posts.append((writer, 3))
            saved = dict(json.loads(path.read_text()), state="answered", status=200,
                         response=base64.b64encode(payload).decode())
            path.write_text(json.dumps(saved))
            return saved

        with TemporaryDirectory() as root:
            worker = bridge.Bridge.__new__(bridge.Bridge)
            worker.call_provider = accept
            for writer, reply in (("aa", "cc"), ("bb", "dd")):
                if writer == "aa" or rewind:
                    worker.state = Path(root) / writer
                    (worker.state / "calls").mkdir(parents=True)
                    worker.allowance_file = worker.state / "allowance.json"
                    worker.allowance = {"sequence": 0}
                response, _ = worker.response_for(writer, request)
                rows.append(dict(deploy_id=writer, signer="iter", record=request))
                rows.append(dict(deploy_id=reply, signer="bridge", record=response))
            if timeout:
                # Either side of acceptance can lose the reply. No repeat.
                later = records.request_record("fixture", 2, b'{"messages":[]}')
                response, _ = worker.response_for("ee", later)
                assert response["outcome"] == "unknown"
                rows.append(dict(deploy_id="ee", signer="iter", record=later))
                rows.append(dict(deploy_id="ff", signer="bridge", record=response))
        return posts, rows

    cached, rows = charged(False)
    repeated, restored = charged(True)
    assert cached == [("aa", 3)] and repeated == [("aa", 3), ("bb", 3)] and rows == restored
    print("identical export with one or two acceptances ($0.003 or $0.006):",
          render(rows).splitlines()[-1])

    # The fake provider charges $0.005 for accepting ee. Even when
    # the first answer was reused, the second attempt can put the
    # total above the sum of all costs visible in this session.
    before, lost = charged(False, timeout="before")
    after, served = charged(False, timeout="after")
    assert before == cached and after == [*cached, ("ee", 5)] and lost == served
    text = render(lost)
    assert "outcome unknown" in text
    totals = [sum(cost for _, cost in log) for log in (before, after)]
    assert totals == [3, 8]
    print(f"same export including unknown attempt 2 (${totals[0] / 1000:.3f} or ${totals[1] / 1000:.3f}):",
          text.splitlines()[-1])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--if-checkout", type=Path, default=Path(__file__).resolve().parents[2] / "if")
    parser.add_argument("--legacy-trim", action="store_true", help="expect the old common-prefix printer")
    args = parser.parse_args()
    checkout = args.if_checkout.resolve()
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
    transcript(checkout, records, bridge, legacy=args.legacy_trim)
