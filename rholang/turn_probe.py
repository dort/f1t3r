"""Replace helpers across model and send boundaries during queue, activation and rollback."""
import argparse
from contextlib import contextmanager
from dataclasses import asdict, replace
import json
from multiprocessing import get_context
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import uuid

from experiments.gslt.task_changes import encode
from . import helpers, turn_worker
from .bound import LOCAL_KEYS, URI
from .deploy import digest
from .effects import Held
from .probe import Trace, require
from .revisions import Expected
from .transport import ROOT, TestShard
from .turns import Call, State, install, packages


@contextmanager
def fresh_worker(view, receipts, checkout, cut):
    """The child gets one verified view and the destination logs, never a prior worker journal."""
    ctx = get_context("spawn")
    parent, child = ctx.Pipe()
    process = ctx.Process(target=turn_worker.worker, args=(child, view, receipts, checkout, cut))
    process.start()
    child.close()
    try:
        require(parent.poll(20), "no helper proposal")
        yield parent, parent.recv()
        process.join(20)
        expected = {None: 0, "before-start": 21, "before-effect": 22, "after-effect": 23}[cut]
        require(process.exitcode == expected, f"unexpected helper exit {process.exitcode}")
    finally:
        parent.close()
        if process.is_alive():
            process.terminate()
        process.join(5)
        process.close()


class Trial:
    def __init__(self, header, directory, checkout=None, submit=None, saved=None):
        require(header["protocol"] == "turns" and header["mode"] in ("reference", "shard"), "wrong protocol")
        require(type(header["guards"]) is bool and header["stop"] in ("", "model", "send.0"), "bad scenario")
        self.keys = header["keys"]
        self.guards, self.stop = header["guards"], header["stop"]
        self.run = header["run"]
        self.installation = install(self.run, self.keys)
        if header["mode"] == "reference":
            require(self.keys == LOCAL_KEYS and submit is None, "wrong local keys or transport")
        else:
            require(submit is not None or saved is not None, "missing shard transport")
        self.trace = Trace(self.run, "shard" if header["mode"] == "shard" else "table")
        self.state = State()
        self.uri = None
        self.directory, self.checkout = directory, checkout
        self.receipts = directory / "receipts"
        self.submit, self.saved = submit, saved

    def issue(self, role, cmd, expected="Ignored"):
        """Validate the full predicted state, signer, term and observed deploy before continuing."""
        trace = self.trace
        term = self.installation if cmd is None else cmd.term(self.run, self.uri)
        command = asdict(cmd) if cmd else None
        if self.saved is not None:
            row = next(self.saved, None)
            require(row and encode(row["command"]) == encode(command), "missing or changed command")
            deploy = row["deploy"]
        elif self.submit:
            row = self.submit(role, cmd, trace.queue, self.uri)
            deploy = row["deploy"]
        else:
            deploy = f"local-{len(trace.seen)+1}"
        if cmd is None:
            after, kind = self.state, "Installed"
        else:
            after, kind = self.state.predict(role, cmd, deploy)
        require(kind == expected, f"oracle expected {expected}, predicted {kind}")
        receipt = after.receipt(self.run, kind, deploy)
        if self.saved is None:
            if self.submit is None:
                local = dict(receipt, uri="rho:id:" + "a"*54) if cmd is None else receipt
                row = dict(deploy=deploy, status="simulated", signer=self.keys[role], receipt=local,
                           validator=None, block=None, ms=0, term_sha256=digest(term), queue=trace.queue)
            row["command"] = command
            helpers.append(self.directory / "trace.jsonl", row)
        require(row["signer"] == self.keys[role], "unexpected signer")
        if cmd is None:
            actual = dict(row["receipt"])
            self.uri = actual.pop("uri")
            require(URI.fullmatch(self.uri), "invalid registry URI")
            row = dict(row, receipt=actual)
        require(encode(row["receipt"]) == encode(receipt), f"unexpected controller state at {kind}")
        trace.accept_observation(row, term, Expected(receipt), kind, role != "owner")
        self.state = after
        return row["receipt"]

    def inspect(self):
        return self.issue("helper", Call("Inspect"), "Observed")

    def handle(self, view, cmd, op, cut, channel=None):
        require(cmd.op == op, "wrong recovery proposal")
        if cut == "before-start":
            return
        if op == "Start":
            started = self.issue("helper", cmd, "Started")
            observed = self.inspect()
            turn_worker.confirm(view, started, observed)
            if channel:
                channel.send((started, observed))
        else:
            self.issue("helper", cmd, {"Answer": "Selected", "Finish": "Finished"}[op])

    def visit(self, op, cut=None):
        view = self.inspect()
        if self.saved is not None:
            # The completed audit already contains the later effect. Never dispatch on replay.
            if op == "Start":
                model = view["phase"] == "model-ready"
                cmd = self.state.call("Start", ref=self.state.request if model else self.state.action,
                                      body="model" if model else "send.0")
            else:
                try:
                    cmd = turn_worker.propose(view, self.receipts)
                except Held:
                    require(op == "Hold", "missing or conflicting outcome")
                    return
            self.handle(view, cmd, op, cut)
        else:
            with fresh_worker(view, self.receipts, self.checkout, cut) as (channel, (kind, value)):
                if op == "Hold":
                    require(kind == "held", "worker tried to continue without evidence")
                    return
                require(kind == "proposal", f"worker held: {value}")
                self.handle(view, value, op, cut, channel)

    def step(self, index, target):
        base, successor, last = packages()
        hear = self.state.call("Hear", target=target, body="open_tasks")
        if self.guards:
            self.issue("helper", hear)
            if index == 1:
                self.issue("agent", replace(hear, target=base))
        self.issue("agent", hear, "Activated" if index == 1 else "Offered")
        if index == 0:
            self.visit("Start", "before-start")
        for slot in ("model", "send.0"):
            model = slot == "model"
            stop = index == 1 and self.stop == slot
            lost = (index == 0 and model) or (index == 1 and not model)
            cut = "before-effect" if stop else ("after-effect" if lost else None)
            self.visit("Start", cut)
            state = self.state
            ref, claim = (state.request, state.model_start) if model else (state.action, state.send_start)
            hold = state.call("Unknown", ref=ref, claim=claim, body=slot)
            if self.guards:
                self.issue("helper", state.call("Start", ref=ref, body=slot))
                self.issue("helper", hold)
                wrong = state.call("Answer" if model else "Finish", ref=ref, claim="other",
                                   body="open_tasks" if model else "SUCCESS")
                self.issue("helper", wrong)
                if index == 2:
                    # Even with the restored package and current position, a complete
                    # pair of old offer and winning Start IDs cannot finish this turn.
                    first = state.history[0]
                    old_ref, old_start = first[3:5] if model else first[5:7]
                    self.issue("helper", replace(wrong, ref=old_ref, claim=old_start))
            if stop or lost:
                self.issue("owner", hold, "Held")
                queue = state.call("Queue", target=successor if index == 0 else last, ref=state.request)
                if self.guards:
                    self.issue("agent", replace(queue, ref="other"))
                self.issue("agent", queue, "Queued")
                self.issue("owner", state.call("Rollback", target=base))
                self.issue("agent", hear)
            if stop:
                self.visit("Hold")
                self.visit("Hold")
                return False
            self.visit("Answer" if model else "Finish")
            if model:
                require(self.state.ids == [["A"], ["A", "C"], ["A", "D"]][index], "wrong pinned selector")
        return True

    def exercise(self):
        base, successor, _ = packages()
        self.issue("owner", None, "Installed")
        require(self.step(0, base), "early stop")
        if self.step(1, successor):
            self.issue("agent", self.state.call("AddD"), "Added")
            rollback = self.state.call("Rollback", target=base)
            if self.guards:
                self.issue("agent", rollback)
            self.issue("owner", rollback, "Restored")
            require(not self.state.pending, "stale proposal survived")
            self.step(2, base)
        if self.saved is not None:
            require(next(self.saved, None) is None, "trailing observation")
        expected = {f"{i}-{name}.jsonl" for i in range(len(self.state.history))
                    for name in ("provider", "inbox")}
        if self.stop == "send.0":
            expected.add("1-provider.jsonl")
        require({p.name for p in self.receipts.iterdir()} == expected, "extra or missing effect log")
        require(self.state.phase == {"": "idle", "model": "model-held", "send.0": "send-held"}[self.stop],
                "unexpected final phase")
        return dict(observations=len(self.trace.seen), phase=self.state.phase,
                    results=[record[-1] for record in self.state.history],
                    calls=len(self.state.history) + int(self.stop == "send.0"), deliveries=len(self.state.history))


def verify(directory):
    header, *rows = helpers.read(directory / "trace.jsonl")
    result = Trial(header, directory, saved=iter(rows)).exercise()
    return dict(mode=header["mode"], **result)


def drive(directory, checkout, guards=False, shard=False, stop=""):
    directory.mkdir(parents=True, exist_ok=False)
    (directory / "receipts").mkdir()
    with TemporaryDirectory() as work:
        run, keys, submit = uuid.uuid4().hex, LOCAL_KEYS, None
        if shard:
            from failure_tests.chain_failure_tests import Run
            public = Run(checkout.resolve(), Path(work)).keys
            keys = dict(agent=public["iter"], helper=public["bridge"], owner=public["owner"])
            transport = TestShard(checkout)

            def submit(role, cmd, queue, uri):
                return transport.submit(run, cmd, False, queue, role=role, keys=keys, uri=uri,
                                        fixture=Path(work), turns=True)
        header = dict(protocol="turns", mode="shard" if shard else "reference",
                      run=run, keys=keys, guards=guards, stop=stop)
        helpers.append(directory / "trace.jsonl", header)
        Trial(header, directory, checkout, submit).exercise()
    return verify(directory)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--if-checkout", type=Path, default=os.getenv("F1T3R_IF_CHECKOUT", ROOT.parent / "if"))
    parser.add_argument("--shard", action="store_true")
    parser.add_argument("--guards", action="store_true")
    parser.add_argument("--stop", choices=("model", "send.0"), default="")
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    if args.verify:
        if args.guards or args.shard or args.stop:
            parser.error("verify uses only the saved run")
        result = verify(args.directory)
    else:
        result = drive(args.directory, args.if_checkout, args.guards, args.shard, args.stop)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
