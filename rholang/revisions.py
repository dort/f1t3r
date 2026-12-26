"""Compare a closed Rholang catalog with the executable change model step by step."""
import argparse
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import uuid

from experiments.gslt import task_changes as model
from . import helpers
from .bound import LOCAL_KEYS, URI, bind_signers, invoke
from .deploy import digest
from .probe import Trace, require
from .protocol import run_id
from .transport import ROOT, TestShard

SOURCE = Path(__file__).with_suffix(".rho")
PACKAGES = {"base": ("open",), "next": ("open", "waiting"), "last": ("waiting", "open")}


def prepare(state, name, root):
    request = "create" if name == "base" else "include-waiting"
    model.propose(state, name, state["revision"], request, model.draft(*PACKAGES[name]))
    model.test_draft(state, name)
    for worker in ("two", "three"):
        model.publish(state, name, root, worker)


def catalog():
    """Run the protected test, predecessor and publication checks before emitting code."""
    state = model.initial()
    with TemporaryDirectory() as folder:
        root = Path(folder)
        for name in PACKAGES:
            prepare(state, name, root)
            require(model.activate(state, name, root) == "activated", "catalog approval failed")
    return state["changes"]


def install(run, keys):
    return render_catalog(SOURCE, run, keys)


def render_catalog(template, run, keys):
    source = bind_signers(template.read_text(), run, keys)
    arms = []
    for name, entry in catalog().items():
        identity = entry["digest"]
        source = source.replace(name.upper() + "_ID", identity)
        for status in entry["draft"]["rule"]["include"]:
            require(status in model.STATUSES, "unrecognized selector")
            arms.append(f'["{identity}", "{status}"] => selectRows!(rule, tail, ids ++ [head.nth(0)], *out)')
    return source.replace("SELECTOR_ARMS", "\n          ".join(arms))


@dataclass(frozen=True)
class Change:
    op: str
    base: int
    position: int
    target: str

    def term(self, run, uri):
        require(self.op in ("Begin", "Queue", "Finish", "Rollback", "AddD"), "unexpected operation")
        require(type(self.base) is int and type(self.position) is int
                and 0 < self.base < 2**63 and 0 <= self.position < 2**63, "invalid step")
        require(re.fullmatch("[0-9a-f]{64}", self.target), "bad package ID")
        return invoke(uri, [run_id(run), self.op, self.base, self.position, self.target])


@dataclass
class Expected:
    receipt_fields: dict

    def receipt(self, run, kind):
        return dict(self.receipt_fields, run=run, kind=kind)


def scenario(root, guards):
    """The host oracle changes state only for the selected authorized transitions."""
    state = model.initial()
    state["rows"].append(["C", "waiting"])
    prepare(state, "base", root)
    require(model.activate(state, "base", root) == "activated", "initial package missing")
    entries = catalog()
    ids = {name: entry["digest"] for name, entry in entries.items()}
    a, b, c = (ids[name] for name in PACKAGES)
    bindings = {}
    yield "owner", None, "Installed", Expected(dict(version=1))

    def expect(role, cmd, kind="Ignored"):
        if kind in ("Bound", "Activated"):
            binding = state["step"]
            bindings[binding["id"]] = binding["digest"]
        pending = state["pending"]
        history = [[int(i), item["revision"], bindings[i], item["value"]]
                   for i, item in sorted(state["results"].items())]
        return role, cmd, kind, Expected(dict(version=state["revision"], active=ids[state["active"]],
                                             busy=state["step"] is not None,
                                             pending=pending["digest"] if pending else "",
                                             rows=model.snapshot(state["rows"]), history=history))

    model.begin(state, "0")
    yield expect("agent", Change("Begin", 1, 0, a), "Bound")
    prepare(state, "next", root)
    queue = Change("Queue", 1, 0, b)
    if guards:
        yield expect("helper", queue)
        yield expect("agent", Change("Queue", 1, 0, c))
    require(model.activate(state, "next", root) == "queued", "proposal missing")
    yield expect("agent", queue, "Queued")
    state = model.snapshot(state)
    if guards:
        yield expect("agent", queue)
        yield expect("helper", Change("Finish", 1, 0, b))
    model.finish(state, "0", 1, root, "two")
    yield expect("helper", Change("Finish", 1, 0, a), "Finished")
    if guards:
        yield expect("agent", Change("Begin", 1, 1, a))
    model.begin(state, "1", root)
    yield expect("agent", Change("Begin", 1, 1, b), "Activated")
    prepare(state, "last", root)
    require(model.activate(state, "last", root) == "queued", "second proposal missing")
    yield expect("agent", Change("Queue", 2, 1, c), "Queued")
    if guards:
        yield expect("owner", Change("Rollback", 2, 1, a))
    model.finish(state, "1", 2, root, "three")
    yield expect("helper", Change("Finish", 2, 1, b), "Finished")
    state["rows"].append(["D", "open"])
    yield expect("agent", Change("AddD", 2, 2, b), "Added")
    restore = Change("Rollback", 2, 2, a)
    if guards:
        yield expect("agent", restore)
    model.rollback(state, "restore", 2, root)
    require(state["changes"]["last"]["status"] == "stale", "pending base survived rollback")
    yield expect("owner", restore, "Restored")
    state = model.snapshot(state)
    if guards:
        yield expect("owner", restore)
        yield expect("agent", Change("Begin", 2, 2, c))
    model.begin(state, "2", root)
    yield expect("agent", Change("Begin", 3, 2, a), "Bound")
    if guards:
        yield expect("helper", Change("Finish", 1, 2, a))
    model.finish(state, "2", 3, root, "two")
    yield expect("helper", Change("Finish", 3, 2, a), "Finished")


def execute(root, header, directory, submit=None, saved=None):
    """Read only a verified installation URI. Compare each expected state and signed receipt."""
    run, keys, guards = header["run"], header["keys"], header["guards"]
    require(header["protocol"] == "revisions" and type(guards) is bool, "wrong header")
    require(header["mode"] in ("reference", "shard"), "unknown mode")
    if header["mode"] == "reference":
        require(keys == LOCAL_KEYS, "unexpected reference signers")
    trace = Trace(run, "shard" if header["mode"] == "shard" else "table")
    uri = None
    for role, cmd, kind, after in scenario(root, guards):
        source = install(run, keys) if cmd is None else cmd.term(run, uri)
        if saved is not None:
            record = next(saved, None)
            require(record is not None, "missing observation")
        elif submit:
            record = submit(role, cmd, trace.queue, uri)
            helpers.append(directory / "trace.jsonl", record)
        else:
            require(trace.mode == "table" and keys == LOCAL_KEYS, "unexpected local mode")
            receipt = after.receipt(run, kind)
            if cmd is None:
                receipt["uri"] = "rho:id:" + "a"*54
            record = dict(receipt=receipt, deploy=f"local-{len(trace.seen)+1}", signer=keys[role],
                          validator=None, block=None, ms=0, status="simulated",
                          term_sha256=digest(source), queue=trace.queue)
            helpers.append(directory / "trace.jsonl", record)
        require(record["signer"] == keys[role], "unexpected signer")
        if cmd is None:
            receipt = dict(record["receipt"])
            uri = receipt.pop("uri")
            require(URI.fullmatch(uri), "invalid URI")
            record = dict(record, receipt=receipt)
        require(model.encode(record["receipt"]) == model.encode(after.receipt(run, kind)),
                f"unexpected state at {kind}")
        trace.accept_observation(record, source, after, kind, role != "owner")
    if saved is not None:
        require(not list(saved), "trailing observations")
    history = after.receipt_fields["history"]
    return dict(mode="shard" if trace.mode == "shard" else "reference", observations=len(trace.seen),
                revisions=[item[1] for item in history], results=[item[3] for item in history])


def verify(directory):
    header, *records = helpers.read(directory / "trace.jsonl")
    with TemporaryDirectory() as tmp:
        return execute(Path(tmp), header, directory, saved=iter(records))


def drive(directory, checkout, guards=False, shard=False):
    directory.mkdir(parents=True, exist_ok=False)
    with TemporaryDirectory() as tmp, TemporaryDirectory() as work:
        run, keys, submit = uuid.uuid4().hex, LOCAL_KEYS, None
        if shard:
            from failure_tests.chain_failure_tests import Run
            public = Run(checkout.resolve(), Path(work)).keys
            keys = dict(agent=public["iter"], helper=public["bridge"], owner=public["owner"])
            transport = TestShard(checkout)

            def submit(role, cmd, queue, uri):
                return transport.submit(run, cmd, False, queue, role=role, keys=keys,
                                        uri=uri, fixture=Path(work), revisions=True)
        header = dict(protocol="revisions", mode="shard" if shard else "reference",
                      run=run, keys=keys, guards=guards)
        helpers.append(directory / "trace.jsonl", header)
        execute(Path(tmp), header, directory, submit=submit)
    return verify(directory)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--if-checkout", type=Path, default=os.getenv("F1T3R_IF_CHECKOUT", ROOT.parent / "if"))
    parser.add_argument("--shard", action="store_true")
    parser.add_argument("--guards", action="store_true")
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    if args.verify:
        if args.guards or args.shard:
            parser.error("verify uses the mode in the saved run")
        result = verify(args.directory)
    else:
        result = drive(args.directory, args.if_checkout, args.guards, args.shard)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
