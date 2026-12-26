"""Drive one test conversation or recheck a saved evidence directory."""
import argparse
from contextlib import nullcontext
from dataclasses import replace
from pathlib import Path
import json
import os
import re
import uuid

from . import helpers
from .deploy import digest, source
from .effects import Journal
from .protocol import Event, State, check_receipt, run_id
from .transport import ROOT, Table, TestShard, validator_loss


def continuation(run, guards, answer_text):
    """Yield (event, use second signer) after the first provider receipt."""
    answer = Event("Answer", answer_text)
    result = Event("Result", "SUCCESS", slot="send.0")
    if guards:
        yield Event("Hear", "ping." + run), False
        yield result, False  # no send yet
        yield answer, True
        yield Event("Unknown"), False
        yield Event("Inspect"), False
        yield replace(answer, attempt=2), False
        yield replace(answer, version=2), False
        yield replace(answer, route="chat.2"), False
    yield answer, False
    if guards:
        yield answer, False
        yield replace(result, event="other"), False
        yield replace(result, slot="send.1"), False
        yield replace(result, body="FAILED"), False
    yield result, False
    if guards:
        yield result, False
        yield Event("Inspect"), False


def require(condition, message):
    if not condition:
        raise ValueError(message)


class Trace:
    """Check each observation before allowing effects. Reused for offline audit."""

    def __init__(self, run, mode):
        self.run = run_id(run)
        self.mode = mode
        self.state = State()
        self.signer = None
        self.seen = set()
        self.actions = {}
        self.validators = {}

    @property
    def queue(self):
        # Install via the validator that the optional outage removes.
        return 3 if not self.seen else 1 + (len(self.seen) - 1) % 2

    def accept(self, record, event, foreign):
        if event is None:
            after, kind = self.state, "Installed"
        else:
            after, kind = (self.state, "Denied") if foreign else self.state.advance(event)
        return self.accept_observation(record, source(self.run, event), after, kind, foreign)

    def accept_observation(self, record, expected_term, after, kind, foreign=False, *, action_scope=None):
        require(type(record["queue"]) is int and record["queue"] == self.queue, "wrong test queue")
        require(record["term_sha256"] == digest(expected_term), "wrong deploy term")
        require(type(record["ms"]) is int and record["ms"] >= 0, "invalid timing")
        key = record["deploy"]
        require(key not in self.seen, "replayed deploy receipt")
        if self.mode == "shard":
            require(record["status"] == "finalized", "unsettled deploy")
            for value in (record["block"], key, record["signer"], record["validator"]):
                require(isinstance(value, str) and re.fullmatch("[0-9a-f]{64,}", value),
                        "missing block, deploy or signer")
            validator = self.validators.setdefault(self.queue, record["validator"])
            require(validator == record["validator"] and
                    len(set(self.validators.values())) == len(self.validators), "test route changed")
        else:
            require(self.mode == "table" and record["status"] == "simulated"
                    and record["block"] is None and record["validator"] is None
                    and key == f"local-{len(self.seen)+1}",
                    "local run mislabeled")
        if kind == "Installed":
            require(not self.seen and not foreign, "unexpected installation")
            self.signer = record["signer"]
        else:
            require(self.signer and (record["signer"] != self.signer) == foreign,
                    "unexpected signer")
        check_receipt(record["receipt"], after.receipt(self.run, kind))
        if kind in ("Ask", "Run", "Noted"):
            permission = kind if action_scope is None else (action_scope, kind)
            require(permission not in self.actions, f"duplicate {kind} permission")
            self.actions[permission] = key
        self.seen.add(key)
        self.state = after
        return kind

    def finish(self, directory):
        require(self.state.phase == "done" and list(self.actions) == ["Ask", "Run", "Noted"],
                "incomplete effect history")
        helpers.verify_effects(directory, self.run, self.actions["Ask"], self.actions["Run"])


def drive(directory, checkout, transport, guards=False, loss=False):
    require(not loss or transport.mode == "shard", "loss test requires the isolated shard")
    handler = helpers.provider_handler(checkout)
    run = uuid.uuid4().hex
    directory.mkdir(parents=True, exist_ok=False)
    journal = Journal(directory, run)
    journal.initialize()
    header = {"run": run, "mode": transport.mode, "guards": guards, "loss": loss}
    trace = Trace(run, transport.mode)

    def log(record):
        helpers.append(directory / "trace.jsonl", record)

    def command(event, foreign):
        record = transport.submit(run, event, foreign, trace.queue)
        log(record)
        kind = trace.accept(record, event, foreign)
        print(f'{record["deploy"][:16]}  {kind:10}  {trace.state.phase:8}  {record["ms"]} ms', flush=True)
        if kind in ("Ask", "Run"):
            journal.remember(record)
            return journal.resolve(kind, handler)
        return None

    log(header)
    command(None, False)
    with validator_loss(log) if loss else nullcontext():
        answer = command(Event("Hear", "ping." + run), False)
        for step in continuation(run, guards, answer):
            command(*step)
        trace.finish(directory)
    return verify(directory)


def verify(directory):
    """Replay the complete expected scenario. Truncations and trailing data fail."""
    records = iter(helpers.read(directory / "trace.jsonl"))

    def take():
        record = next(records, None)
        require(type(record) is dict, "incomplete trace")
        return record

    header = take()
    run, mode, guards, loss = (header[k] for k in ("run", "mode", "guards", "loss"))
    require(type(loss) is bool and type(guards) is bool and (not loss or mode == "shard"),
            "invalid scenario")
    trace = Trace(run, mode)
    trace.accept(take(), None, False)
    if loss:
        start = take()
        require(start["outage"] == "before-input" and start["validator"]["status"] == "exited",
                "missing evidence of outage before input")
    trace.accept(take(), Event("Hear", "ping." + run), False)
    for step in continuation(run, guards, "pong." + run):
        trace.accept(take(), *step)
    if loss:
        end, restored = take(), take()
        require(end == dict(start, outage="after-delivery"), "validator changed before delivery")
        node = restored["validator"]
        require(restored["outage"] == "restored" and node["identity"] == start["validator"]["identity"]
                and node["status"] == "running" and node["health"] == "healthy", "missing recovery")
    require(list(records) == [], "unexpected trailing observations")
    trace.finish(directory)
    return dict(header, observations=len(trace.seen), provider_receipts=1, deliveries=1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="new output directory, or existing one with --verify")
    parser.add_argument("--if-checkout", type=Path, default=os.environ.get("F1T3R_IF_CHECKOUT", ROOT.parent / "if"))
    parser.add_argument("--guards", action="store_true", help="exercise duplicate, stale and held cases")
    parser.add_argument("--shard", action="store_true", help="use installed if-iter image and test shard")
    parser.add_argument("--loss", action="store_true", help="stop and restore test.validator3 during the run")
    parser.add_argument("--verify", action="store_true", help="check existing files only")
    args = parser.parse_args()
    if args.verify:
        if args.loss or args.shard or args.guards:
            parser.error("--verify reads its mode from the trace")
        result = verify(args.directory)
    else:
        if args.loss and not args.shard:
            parser.error("--loss requires --shard")
        transport = TestShard(args.if_checkout) if args.shard else Table()
        result = drive(args.directory, args.if_checkout, transport, args.guards, args.loss)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
