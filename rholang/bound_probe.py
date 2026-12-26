"""Three signers and controller-owned action identities. Default is a local table run."""
import argparse
from dataclasses import asdict, replace
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import uuid

from . import helpers
from .bound import Call, LOCAL_KEYS, State, Table, URI, expected, install, normalized
from .deploy import digest
from .effects import Held, Journal
from .probe import Trace, require
from .transport import ROOT, TestShard


def intent(directory, run, request):
    completion = helpers.provider_response(directory, run, request)
    target = helpers.completion(run)
    raw = completion["choices"][0]["message"]["tool_calls"][0]["function"]["arguments"]
    target["choices"][0]["message"]["tool_calls"][0]["function"]["arguments"] = raw
    require(completion == target, "unexpected tool selection")
    return normalized(run, raw)


class BoundTrace(Trace):
    def __init__(self, header):
        require(header["protocol"] == "bound" and type(header["guards"]) is bool, "wrong protocol")
        super().__init__(header["run"], header["mode"])
        self.keys = header["keys"]
        if self.mode == "table":
            require(self.keys == LOCAL_KEYS, "unexpected local keys")
        self.installation = install(self.run, self.keys)
        self.state = State()
        self.uri = None

    def accept(self, record, role, cmd):
        require(record["signer"] == self.keys[role], "unexpected role signer")
        require(record["command"] == (asdict(cmd) if cmd else None), "unexpected command")
        if cmd is None:
            require(role == "owner", "wrong installer")
            receipt = dict(record["receipt"])
            uri = receipt.pop("uri")
            require(URI.fullmatch(uri), "missing registry address")
            self.accept_observation(dict(record, receipt=receipt), self.installation, self.state, "Installed")
            self.uri = uri
            return "Installed"
        after, kind = self.state.predict(self.run, role, cmd, record["deploy"])
        return self.accept_observation(record, cmd.term(self.run, self.uri), after, kind, role != "owner")

    def continuation(self, directory):
        """Return a proposal and required signer. No authority to assert Unknown or dispatch."""
        state = self.state
        if state.phase == "received":
            return "agent", Call("Ask", "model")
        if state.phase == "model-ready":
            return "helper", Call("Start", "model", ref=state.request)
        try:
            if state.phase in ("waiting", "model-held", "send-ready"):
                proof = intent(directory, self.run, state.request)
                if state.phase == "send-ready":
                    require(helpers.read(directory / "intent.jsonl") == [proof], "changed intent")
                    return "helper", Call("Start", "send.0", ref=state.action)
                return "helper", Call("Send", "send.0", proof["digest"], state.request)
            if state.phase in ("sending", "send-held"):
                result = helpers.verify_inbox(directory, self.run, state.action)
                return "helper", Call("Result", "send.0", result, state.action)
        except (OSError, ValueError, LookupError, TypeError) as exc:
            raise Held("no matching independent evidence") from exc
        return None


def recover(directory):
    header, *records = helpers.read(directory / "trace.jsonl")
    require(records, "missing installation")
    trace = BoundTrace(header)
    roles = {key: role for role, key in trace.keys.items()}
    for i, record in enumerate(records):
        cmd = record["command"]
        require((i == 0) == (cmd is None), "expected one initial installation")
        trace.accept(record, roles[record["signer"]], Call(**cmd) if cmd is not None else None)
    return trace.continuation(directory)


def exercise(run, guards, submit):
    def expect(kind, role, cmd=None):
        actual, key = submit(role, cmd)
        require(kind == actual, f"expected {kind}, got {actual}")
        return key

    expect("Installed", "owner")
    hear = Call("Hear", "input", "ping." + run)
    ask = Call("Ask", "model")
    if guards:
        expect("Ignored", "helper", hear)
        expect("Ignored", "agent", replace(hear, call=1))
    expect("Received", "agent", hear)
    if guards:
        expect("Ignored", "owner", ask)
        expect("Ignored", "agent", replace(ask, depends=""))
    ask_id = expect("Ask", "agent", ask)
    start = Call("Start", "model", ref=ask_id)
    if guards:
        expect("Ignored", "agent", start)
        expect("Ignored", "helper", replace(start, ref="other"))
    expect("Started", "helper", start)
    send = Call("Send", "send.0", expected(run)["digest"], ask_id)
    if guards:
        unknown = Call("Unknown", "model", ref=ask_id)
        expect("Ignored", "helper", start)
        expect("Ignored", "agent", unknown)
        expect("Ignored", "helper", unknown)
        expect("Held", "owner", unknown)
        expect("Ignored", "helper", replace(send, body="stale"))
        expect("Ignored", "helper", replace(send, tool="0" * 64))
    send_id = expect("Run", "helper", send)
    claim = Call("Start", "send.0", ref=send_id)
    if guards:
        expect("Ignored", "helper", replace(claim, ref=ask_id))
        expect("Ignored", "owner", claim)
    expect("Started", "helper", claim)
    done = Call("Result", "send.0", "SUCCESS", send_id)
    if guards:
        expect("Ignored", "helper", claim)
        expect("Held", "owner", Call("Unknown", "send.0", ref=send_id))
        expect("Ignored", "helper", replace(done, ref=ask_id))
        expect("Ignored", "agent", done)
    expect("Noted", "helper", done)
    if guards:
        expect("Ignored", "helper", done)


def drive(directory, checkout, guards=False, fixture=None):
    directory.mkdir(parents=True, exist_ok=False)
    run = uuid.uuid4().hex
    keys, transport = LOCAL_KEYS, None
    handler = helpers.provider_handler(checkout)
    if fixture is not None:
        # The existing isolated-shard harness creates a disposable third test signer.
        from failure_tests.chain_failure_tests import Run
        public = Run(checkout.resolve(), fixture).keys
        keys = dict(agent=public["iter"], helper=public["bridge"], owner=public["owner"])
        transport = TestShard(checkout)
    header = dict(run=run, protocol="bound", keys=keys, mode="shard" if transport else "table", guards=guards)
    trace = BoundTrace(header)
    table = Table(run, keys)
    journal = Journal(directory, run)
    journal.initialize()
    helpers.append(directory / "trace.jsonl", header)

    def submit(role, cmd):
        if transport:
            record = transport.submit(run, cmd, False, trace.queue, role=role, keys=keys,
                                      uri=trace.uri, fixture=fixture)
        else:
            key = f"local-{len(trace.seen)+1}"
            if cmd is None:
                source = trace.installation
                receipt = dict(trace.state.receipt(run, "Installed"), uri="rho:id:" + "a"*54)
            else:
                source = cmd.term(run, trace.uri)
                after, kind = table.apply(trace.state, keys[role], cmd, key)
                receipt = after.receipt(run, kind)
            record = dict(receipt=receipt, deploy=key, signer=keys[role], validator=None, block=None,
                          ms=0, status="simulated", term_sha256=digest(source), queue=trace.queue)
        record["command"] = asdict(cmd) if cmd else None
        helpers.append(directory / "trace.jsonl", record)
        kind = trace.accept(record, role, cmd)
        print(record["deploy"][:16], role, kind, trace.state.phase, flush=True)
        if kind in ("Ask", "Run", "Started"):
            # The fixture's input and normalized output are fixed by the installed term.
            model = kind == "Ask" or cmd.slot == "model"
            view = dict(record["receipt"], prompt="ping." + run, answer="" if model else "pong." + run)
            grant = dict(record, receipt=view)
            if kind == "Started":
                permission = "Ask" if model else "Run"
                if not model:
                    require(helpers.read(directory / "intent.jsonl") == [intent(directory, run, trace.state.request)],
                            "send intent changed before dispatch")
                journal.started(permission, grant)
                journal.resolve(permission, handler)
                if model:
                    helpers.append(directory / "intent.jsonl", intent(directory, run, trace.state.request))
            else:
                journal.remember(grant)
        return kind, record["deploy"]

    exercise(run, guards, submit)
    return verify(directory)


def verify(directory):
    header, *rows = helpers.read(directory / "trace.jsonl")
    trace = BoundTrace(header)
    records = iter(rows)

    def replay(role, cmd):
        record = next(records, None)
        require(record is not None, "missing observation")
        return trace.accept(record, role, cmd), record["deploy"]

    exercise(trace.run, header["guards"], replay)
    require(not list(records), "unexpected trailing observations")
    require(trace.state.phase == "done" and list(trace.actions) == ["Ask", "Run", "Noted"],
            "incomplete effect history")
    helpers.verify_inbox(directory, trace.run, trace.state.action)
    require(helpers.read(directory / "intent.jsonl") == [intent(directory, trace.run, trace.state.request)],
            "changed intent evidence")
    return dict(mode=trace.mode, observations=len(rows), run=trace.run, calls=1, deliveries=1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--if-checkout", type=Path, default=os.getenv("F1T3R_IF_CHECKOUT", ROOT.parent / "if"))
    parser.add_argument("--shard", action="store_true")
    parser.add_argument("--guards", action="store_true")
    read = parser.add_mutually_exclusive_group()
    read.add_argument("--verify", action="store_true")
    read.add_argument("--recover", action="store_true")
    args = parser.parse_args()
    if (args.verify or args.recover) and (args.guards or args.shard):
        parser.error("read-only operations take the mode from the saved run")
    if args.recover:
        try:
            result = recover(args.directory)
        except Held as exc:
            parser.exit(2, f"held: {exc}\n")
        summary = None if result is None else dict(role=result[0], proposed=asdict(result[1]))
    elif args.verify:
        summary = verify(args.directory)
    elif args.shard:
        with TemporaryDirectory() as temp:
            summary = drive(args.directory, args.if_checkout, args.guards, Path(temp))
    else:
        summary = drive(args.directory, args.if_checkout, args.guards)
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    main()
