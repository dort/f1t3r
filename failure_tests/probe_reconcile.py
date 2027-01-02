"""Compare A6 with synthetic claims written by the reference bridge.

Run below the scan and hold gates. The provider is a local function.
Only the temporary fixture contains a calls directory or an archive.
"""
import argparse
import base64
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from probe_held_restart import load, modules, reference_package


def archive(rows):
    records = [dict(height=i, block=f"{i:064x}", time=i * 1000, deploy_id=writer, signer=role, record=record)
               for i, (writer, role, record) in enumerate(rows, 1)]
    closing = dict(export=1, records=len(records), from_height=1, tip_height=len(records) + 1,
                   tip_block="ff" * 32, signers={"a": "iter", "b": "bridge"})
    return "".join(json.dumps(row, sort_keys=True) + "\n" for row in [*records, closing])


def check(records, bridge, reconcile, root):
    before, current = root / "before", root / "current"
    for state in (before, current):
        (state / "calls").mkdir(parents=True)
    posts = []

    def serve(path, digest, writer, session, attempt, body):
        saved = json.loads(path.read_text())
        assert saved["state"] == "sent" and saved["request_deploy_id"] == writer
        posts.append(writer)
        saved.update(state="answered", status=200, response=base64.b64encode(b'{"usage":{"cost":0.25}}').decode())
        path.write_text(json.dumps(saved))
        return saved

    worker = bridge.Bridge.__new__(bridge.Bridge)
    worker.state, worker.call_provider = current, serve
    worker.allowance_file, worker.allowance = current / "allowance.json", {"sequence": 0}

    def publish(writer, reply, body):
        request = records.request_record("fixture", 1, body)
        assert bridge.well_formed(request)
        response, sequence = worker.response_for(writer, request)
        assert sequence == 1
        return (writer, "iter", request), (reply, "bridge", response)

    first, answered = publish("aa", "11", b"{}")
    repeat, again = publish("bb", "22", b"{}")
    different, rejected = publish("cc", "33", b"{ }")
    assert posts == ["aa"] and rejected[2]["outcome"] == "rejected"

    def compare(rows, state=current):
        path = root / "records"
        path.write_text(archive(rows))
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            status = reconcile.main([str(path), str(state)])
        return status, out.getvalue()

    good = [first, answered, repeat, again, different, rejected]
    status, output = compare(good)
    assert status == 0 and "1 saved call:" in output and "$0.250000" in output
    assert compare([first])[0] == 0
    assert compare([first, rejected])[0] == 1
    assert compare([first, answered, different, ("33", "bridge", dict(answered[2], request="cc"))])[0] == 1
    print("one POST, two answers, one rejection, cost counted once")

    # Hold the saved claim fixed. Is the body of the deploy it names
    # checked independently of all publications for this attempt?
    wrong = ("aa", "iter", different[2])
    print("changed original without publication", compare([wrong])[0])
    print("changed original, matching repeat answered", compare([wrong, repeat, again])[0])
    print("rejection for the original itself", compare([wrong, ("11", "bridge", dict(rejected[2], request="aa"))])[0])
    for rows in ([first], [first, answered]):
        status, output = compare(rows, before)
        print("old empty copy, responses", len(rows) - 1, "exit", status,
              "reports no arrival", "reached the provider" in output and "never claimed" in output)

    # The archive checks row shape. The bridge also validates the body.
    malformed = dict(first[2], body=first[2]["body"] + ".")
    assert not bridge.well_formed(malformed)
    for label, rows, response in (
        ("invalid base64", [("aa", "iter", malformed)], answered[2]),
        ("non-string body", [("aa", "iter", dict(first[2], body=1))], answered[2]),
        ("non-string reference", [first], dict(answered[2], request=[])),
        ("missing status and body", [first, different],
         {k: v for k, v in rejected[2].items() if k not in ("status", "body")}),
        ("boolean status", [first, different], dict(rejected[2], status=False)),
    ):
        try:
            result = compare([*rows, ("11", "bridge", response)])[0]
        except TypeError:
            result = "TypeError"
        print(label, result)

    # Stop on opposite sides of arrival, before saving a provider result.
    # The same durable claim must survive both stops.
    snapshots = []
    for arrived in (False, True):
        worker.state = root / str(arrived)
        (worker.state / "calls").mkdir(parents=True)
        worker.allowance_file = worker.state / "allowance.json"
        worker.allowance = {"sequence": 0}

        def stop(path, digest, writer, session, attempt, body):
            if arrived:
                posts.append(writer)
            raise InterruptedError

        worker.call_provider = stop
        try:
            worker.response_for("aa", first[2])
        except InterruptedError:
            pass
        result = compare([first], worker.state)
        assert result[0] == 0 and len(posts) == 1 + int(arrived)
        snapshots.append((reconcile.saved_calls(worker.state), result))
    assert snapshots[0] == snapshots[1]
    print("same sent claim and comparison with zero or one arrival")

    # Reuse the durable claim. The bridge must not call stop again.
    path = worker.state / "calls/fixture.1.json"
    sent = json.loads(path.read_text())
    for state in ("sent", "unknown", "answered"):
        call = dict(sent, state=state)
        if state == "answered":
            call.update(status=200, response="e30=")
        path.write_text(json.dumps(call))
        reply = publish("aa", "11", b"{}")[1]
        statuses = [compare(rows, worker.state)[0] for rows in
                    ([first], [first, reply], [wrong], [wrong, reply])]
        print(state, "original then changed, each without and with publication", statuses)
        assert statuses[:2] == [0, 0]

    # Both strings decode to {}. response_for decodes the saved
    # answer and records.response_record encodes the bytes afresh.
    alternate = "e31="
    assert base64.b64decode(alternate, validate=True) == b"{}"
    path.write_text(json.dumps(dict(call, response=alternate)))
    reply = publish("aa", "11", b"{}")[1]
    assert reply[2]["body"] == "e30="
    copied = ("11", "bridge", dict(reply[2], body=alternate))
    print("changed saved encoding, no publication, bridge reply, copied text",
          [compare(rows, worker.state)[0] for rows in ([first], [first, reply], [first, copied])])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--if-checkout", type=Path, default=Path(__file__).resolve().parents[2] / "if")
    checkout = parser.parse_args().if_checkout.resolve()
    records, bridge = modules(checkout)
    with reference_package(checkout, records) as package, TemporaryDirectory() as tmp:
        package.export_records = load("export_records", checkout / "chain_llm/export_records.py")
        check(records, bridge, load("reconcile", checkout / "chain_llm/reconcile.py"), Path(tmp))
