"""Host checks for Codex's corrected page paths and for the flat history, on the test shard.

    pages   rholang/index_cost: for inline, deferred and direct, at the given history lengths: install, the
            completing Note, then every (runner signal, expected record) of page_checks, with the Note's own
            deploy ID as writer.
    flat    rholang/flat_cost: install the flat controller, the completing Note, the two page reads and the
            agent's Step of following(), substituting each read's own deploy ID where the fixture says so.

Every deploy goes through queue 2 (other scenarios on the shard use queue 1, and the timestamp carries the
queue number). For each deploy the script prints whether all four readers report it finalized with one
identical receipt and whether that receipt equals the expected one, and writes the raw reply to trace.jsonl.
A deploy that is refused, stays pending, cannot be read, or whose receipt differs from the expected one on any
reader stops that installation, and the next one starts: a later match cannot stand for an earlier command.
Costs are read by the caller from the observer's block entries.

Usage, from the repository root, with the test shard healthy:
    python3 -B failure_tests/flat_cost_host.py pages|flat DIRECTORY [--turns 0 1 10 100] [--if-checkout ../if]
"""
import argparse
import json
import sys
import time
import uuid
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "failure_tests"))
from activation_race_host import READERS, image  # noqa: E402
from rholang import flat_cost, gslt_probe, index_cost, offset_batch  # noqa: E402
from rholang.bound import URI  # noqa: E402
from rholang.deploy import digest  # noqa: E402
from rholang.bound import invoke  # noqa: E402
from rholang.protocol import check_receipt, run_id  # noqa: E402


def replaced(value, old, new):
    if isinstance(value, list):
        return [replaced(item, old, new) for item in value]
    if isinstance(value, dict):
        return {key: replaced(item, old, new) for key, item in value.items()}
    return new if value == old else value


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("mode", choices=("pages", "flat"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("--if-checkout", type=Path, default=ROOT.parent / "if")
    parser.add_argument("--turns", type=int, nargs="+", default=[0, 1, 10, 100])
    parser.add_argument("--reader", choices=("flat", "offset"), default="flat",
                        help="flat mode only: the page reader of rholang/flat_batch or of rholang/offset_batch")
    arguments = parser.parse_args()
    directory, checkout = arguments.directory.resolve(), arguments.if_checkout.resolve()
    directory.mkdir(parents=True)
    keys = image(directory, checkout, ["keys"])
    trace = open(directory / "trace.jsonl", "w")
    batch = [0]

    def send(role, term, label, expected=None):
        """Returns (deploy ID, receipt or None). expected may be a function of the deploy ID."""
        batch[0] += 1
        result = image(directory, checkout, ["submit"], json.dumps(
            dict(role=role, term=term, queue=2, send_at=time.time() + 3, batch=batch[0])))
        trace.write(json.dumps({"raw": result, "role": role, "queue": 2, "batch": batch[0], "batch_size": 1,
                                "label": label}) + "\n")
        trace.flush()
        views = result["views"]
        states = {reader: str(views.get(reader, {}).get("state"))[:60] for reader in READERS}
        receipts = [views.get(reader, {}).get("receipts") for reader in READERS]
        readable = set(states.values()) == {"DEPLOY_STATE_FINALIZED"} and all(r and len(r) == 1 for r in receipts)
        if readable:
            # The four readers must describe one deploy: the ID the queue returned, the term that was sent, the
            # key of the role, one block, and the same receipt (which for an installation carries its URI).
            # Without this a reply about another installation or signer could pass the receipt comparison.
            sent = dict(deploy=result["deploy"], signer=keys[role], term_sha256=digest(term),
                        block=views[READERS[0]].get("block"))
            differing = [f"{reader} {field}" for reader in READERS for field, value in sent.items()
                         if views[reader].get(field) != value or not value]
            # Receipts are compared with the type-strict check: Python's == takes true for 1.
            for reader, reply in zip(READERS, receipts):
                try:
                    check_receipt(reply[0], receipts[0][0])
                except ValueError:
                    differing.append(f"{reader} receipts")
            if differing:
                readable = False
                print(f"{label}: READERS DISAGREE on {', '.join(differing)[:300]}", flush=True)
        receipt = receipts[0][0] if readable else None
        want = expected(result["deploy"]) if callable(expected) else expected
        same = None
        if readable and isinstance(want, dict) and want.get("kind") == "Installed":
            # The URI is assigned by the node. It is taken from the first reader once it has the registry's
            # form; run, kind and the integer version are fixed, and no other field is allowed.
            uri = receipts[0][0].get("uri")
            if type(uri) is str and URI.fullmatch(uri):
                want = dict(want, uri=uri)
            else:
                # An address that is not of the registry's form is a mismatch, also when all four report it.
                same, receipt, want = False, None, None
                print(f"{label}: MISMATCH installation URI {uri!r}", flush=True)
        if readable and want is not None:
            # Every reader's whole reply is compared with the expected receipt (Codex's check_receipt, which
            # also tells true from 1). A reader that differs from the others fails here too.
            try:
                for reply in receipts:
                    check_receipt(reply[0], want)
                same = True
            except ValueError as error:
                same, receipt = False, None
                print(f"{label}: MISMATCH {str(error)[:300]}", flush=True)
        print(f"{label}: {'four readers, one deploy, block, signer, term and receipt' if readable else states}"
              f"{'' if same is None else ('; equals the expected receipt on all four' if same else '; STOP')}", flush=True)
        return result["deploy"], receipt, same

    def call(run, uri, signal):
        return invoke(uri, [run_id(run), signal])

    with TemporaryDirectory() as temporary:
        paged = Path(temporary) / "paged"
        gslt_probe.drive(paged, "Replace", protocol="paged-batch")
        for turns in arguments.turns:
            run = uuid.uuid4().hex
            if arguments.mode == "flat":
                fixture = offset_batch if arguments.reader == "offset" else flat_cost
                source, command, note = fixture.note_fixture(paged, turns, run, keys)
                _, installed, _ = send("owner", source, f"{arguments.reader} turns {turns} install",
                                       dict(kind="Installed", run=run, version=1))
                if not installed:
                    continue
                uri = installed["uri"]
                writer, receipt, same = send("runner", call(run, uri, command), f"{arguments.reader} turns {turns} Note", note)
                if not receipt:
                    continue
                ids = {}
                for position, (role, signal, expected) in enumerate(
                        flat_cost.following(paged, turns, run, writer, observations=("first", "last"))):
                    name = ("first", "last", "step")[position]
                    for old, new in ids.items():
                        expected = replaced(expected, old, new)
                    deploy, receipt, _ = send(role, call(run, uri, signal), f"{arguments.reader} turns {turns} {signal[0]} ({name})",
                                              lambda deploy, e=expected, n=name: replaced(e, n, deploy))
                    ids[name] = deploy
                    if not receipt:
                        break
            else:
                terms, command, note = index_cost.note_pair(paged, turns, run, keys, include_direct=True)
                for name, term in terms.items():
                    _, installed, _ = send("owner", term, f"{name} turns {turns} install",
                                           dict(kind="Installed", run=run, version=1))
                    if not installed:
                        continue
                    uri = installed["uri"]
                    # The expected Note names the seeded base and no deploy of this run, so it is compared as is.
                    writer, receipt, _ = send("runner", call(run, uri, command), f"{name} turns {turns} Note", note)
                    if not receipt:
                        continue
                    for signal, record in index_cost.page_checks(paged, turns, run, name, writer):
                        # page_checks yields the record without the read's own ID; only that outer ID is added.
                        _, receipt, _ = send(
                            "runner", call(run, uri, signal), f"{name} turns {turns} {' '.join(map(str, signal))[:40]}",
                            lambda deploy, r=record, s=signal: dict(run=run, kind=s[0], effect=["Quiet"],
                                                                     details=[deploy, r]))
                        if not receipt:
                            break


if __name__ == "__main__":
    raise SystemExit(main())
