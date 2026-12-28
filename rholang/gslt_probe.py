"""Exercise Zar's six rewrites and compare isolated copies before an owner decision."""
import argparse
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import uuid

from . import gslt, helpers
from .bound import LOCAL_KEYS, URI
from .deploy import digest
from .probe import Trace, require
from .revisions import Expected
from .transport import ROOT, TestShard

CHOICES = ("Keep", "Augment", "Replace", "Extend")
TASK_PROTOCOLS = ("tasks", "task-send", "task-confirm", "task-buffer", "task-correction", "task-restore",
                  "task-decision", "task-race", "task-batch", "last-batch", "saved-batch", "archived-batch",
                  "paged-batch", "deferred-batch", "direct-batch", "window-batch")


def replay_page_source(source, recorded_hash, *, had_to_string=True):
    """Match exact historic simulations only. New installations always use %%."""
    if digest(source) == recorded_hash:
        return source
    single = source.replace('"${n}" %% {"n": ', '"${n}" % {"n": ')
    if digest(single) == recorded_hash:
        return single
    require(had_to_string, "wrong deploy term")
    original = source
    for field in ("index", "step", "page"):
        original = original.replace('("${n}" %% {"n": ' + field + '})', field + ".toString()")
    require(digest(original) == recorded_hash, "wrong deploy term")
    return original


def exercise(submit, choice):
    """All inputs are ground terms. Outputs are recorded data, never dispatched."""
    def put(role, signal, kind):
        receipt, deploy = submit(role, signal)
        require(receipt["kind"] == kind, f"expected {kind}, saw {receipt['kind']}")
        return receipt, deploy

    def ask(n):
        put("agent", ["Step"], "Ask")
        return ["Next", n]

    put("owner", None, "Installed")
    put("agent", ["Event", "orchard"], "Hear")
    n = ["Zero"]
    after = ask(n)
    put("helper", ["Answer", n, ["Wants", "remember"]], "Act")
    put("helper", ["Result", n, "remember", "saved"], "Note")
    n, after = after, ask(after)
    put("helper", ["Answer", n, ["Says", "thinking"]], "Nag")
    n, after = after, ask(after)
    put("helper", ["Answer", n, ["Rests"]], "Pause")

    trigger = "Invoke" if choice == "Extend" else "Wants"
    rule = ["Rule", trigger, "recall", ["Collect", "User"]]
    receipt, ticket = put("agent", ["Propose", rule], "Reviewed")
    classification, _, original, augmented, alternate = receipt["details"]
    require(receipt["effect"] == ["Quiet"], "a test produced a live effect")
    put("owner", ["Decide", ticket, choice], "Kept" if choice == "Keep" else "Adopted")
    put("agent", ["Event", "garden"], "Hear")
    n, after = after, ask(after)
    external = choice in ("Keep", "Augment")
    live, _ = put("helper", ["Answer", n, [trigger, "recall"]], "Act" if external else "Note")
    if external:
        put("helper", ["Result", n, "recall", "fixture"], "Note")
    n = after
    ask(n)
    put("helper", ["Answer", n, ["Rests"]], "Pause")
    if choice != "Keep":
        put("owner", ["Retire", ticket], "Retired")

    def describe(branch):
        if not branch:
            return None
        result, control = branch
        return dict(rule=result[0], effect=result[2][0], evidence=result[3], control=control[0])

    return dict(choice=choice, classification=classification, original=describe(original),
                augmentation=describe(augmented), alternative=describe(alternate),
                selected=dict(rule=live["kind"], effect=live["effect"][0], evidence=live["details"]))


def execute(directory, header, submit=None, saved=None, *, check_program=None):
    require(header["protocol"] in ("gslt", "learn", "recover", "parent", "compare", "evidence", *TASK_PROTOCOLS)
            and header["choice"] in CHOICES, "wrong protocol")
    kernel, scenario, reference_keys = gslt, exercise, LOCAL_KEYS
    state = [gslt.initial(), [], []]
    options = dict(check_program=check_program) if check_program else {}
    install_options, transition_options = {}, {}
    if header["protocol"] == "learn":
        from . import learn as kernel
        from .learn_probe import exercise as scenario
    elif header["protocol"] == "parent":
        from . import recover as kernel
        from .parent_probe import exercise as scenario
    elif header["protocol"] == "evidence":
        from . import evidence as kernel
        from .evidence_probe import exercise as scenario
        require(header["mode"] == "reference", "four-role experiment is local only")
        reference_keys = kernel.KEYS
        options.update(run=header["run"], replay=saved is not None)
    elif header["protocol"] in TASK_PROTOCOLS:
        if header["protocol"] == "tasks":
            from . import task_tool as kernel
        elif header["protocol"] == "task-send":
            from . import task_send as kernel
            options["hold_send"] = True
        else:
            transition_options["run"] = header["run"]
            options["destination"] = directory / "destination.jsonl"
            if header["protocol"] == "task-confirm":
                from . import task_confirm as kernel
            elif header["protocol"] == "task-buffer":
                from . import task_buffer as kernel
                options["buffering"] = True
            elif header["protocol"] == "task-correction":
                from . import task_correction as kernel
                options["correction"] = True
            elif header["protocol"] == "task-restore":
                from . import task_restore as kernel
                options.update(correction=True, restore=True)
            elif header["protocol"] == "task-decision":
                from . import task_decision as kernel
                options.update(correction=True, restore=True, recover_decisions=True)
            elif header["protocol"] == "task-race":
                from . import task_race as kernel
                options.update(correction=True, restore=True, recover_decisions=True, race=True)
            elif header["protocol"] == "task-batch":
                from . import task_batch as kernel
                options.update(correction=True, restore=True, recover_decisions=True, batch=True)
            elif header["protocol"] in ("last-batch", "saved-batch", "archived-batch",
                                        "paged-batch", "deferred-batch", "direct-batch", "window-batch"):
                if header["protocol"] == "window-batch":
                    from . import window_batch as kernel
                elif header["protocol"] == "direct-batch":
                    from . import direct_batch as kernel
                elif header["protocol"] == "deferred-batch":
                    from . import deferred_batch as kernel
                elif header["protocol"] == "paged-batch":
                    from . import paged_batch as kernel
                elif header["protocol"] == "archived-batch":
                    from . import archived_batch as kernel
                else:
                    from . import last_batch as kernel
                if header["protocol"] == "saved-batch":
                    install_options["retain"] = transition_options["retain"] = True
                options.update(correction=True, restore=True, recover_decisions=True, batch=True, recover_batch=True)
        from .evidence import KEYS as reference_keys
        from .task_probe import exercise as scenario
        require(header["mode"] == "reference", "task tool experiment is local only")
        state = kernel.initial()
        options.update(run=header["run"], replay=saved is not None)
    elif header["protocol"] in ("recover", "compare"):
        from . import recover as kernel
        from .recover_probe import exercise as scenario
        options["replay"] = saved is not None
        if header["protocol"] == "compare":
            options["compare_run"] = header["run"]
    mode, run, keys = header["mode"], header["run"], header["keys"]
    if mode == "reference":
        require(keys == reference_keys and submit is None, "unexpected reference signer")
    else:
        require(mode == "shard" and (submit or saved is not None), "missing shard transport")
    trace = Trace(run, "table" if mode == "reference" else "shard")
    uri = None

    def issue(actor, signal):
        nonlocal state, uri
        call = gslt.Call(signal) if signal else None
        source = call.term(run, uri) if call else kernel.install(run, keys, **install_options)
        if saved is not None:
            row = next(saved, None)
            require(row is not None and row["signal"] == signal, "unexpected or missing signal")
            if not call and header["protocol"] in ("paged-batch", "deferred-batch", "direct-batch", "window-batch"):
                source = replay_page_source(source, row["term_sha256"],
                                            had_to_string=header["protocol"] != "window-batch")
            deploy = row["deploy"]
        elif submit:
            row = submit(actor, call, trace.queue, uri, digest(source))
            deploy = row["deploy"]
        else:
            deploy = f"local-{len(trace.seen)+1}"
        if call:
            kind, state, effect, details = kernel.transition(state, actor, signal, deploy, **transition_options)
            fields = dict(state=state, effect=effect, details=details)
            if options.get("restore") and signal == ["Refresh"]:
                del fields["state"]  # The runner peek omits Past, including on refusal.
            elif options.get("recover_decisions"):
                if kernel.lookup(signal):
                    del fields["state"]
                else:
                    fields["state"] = state[:3]  # Keep decision and batch records out of ordinary reads.
        else:
            kind, fields = "Installed", dict(version=1)
        expected = Expected(fields)
        if saved is None:
            if submit is None:
                receipt = expected.receipt(run, kind)
                if not call:
                    receipt["uri"] = "rho:id:" + "a"*54
                row = dict(signer=keys[actor], deploy=deploy, term_sha256=digest(source), status="simulated",
                           block=None, validator=None, ms=0, queue=trace.queue, receipt=receipt)
            row["signal"] = signal
            helpers.append(directory / "trace.jsonl", row)
        require(row["signer"] == keys[actor], "unexpected signer")
        if not call:
            receipt = dict(row["receipt"])
            uri = receipt.pop("uri")
            require(URI.fullmatch(uri), "invalid URI")
            row = dict(row, receipt=receipt)
        scope = json.dumps(effect[1]) if kind == "Ask" else None
        trace.accept_observation(row, source, expected, kind, actor != "owner", action_scope=scope)
        return row["receipt"], deploy

    result = scenario(issue, header["choice"], **options)
    if saved is not None:
        require(next(saved, None) is None, "extra observation")
    return dict(mode=mode, observations=len(trace.seen), **result)


def verify(directory):
    header, *rows = helpers.read(directory / "trace.jsonl")
    return execute(directory, header, saved=iter(rows))


def drive(directory, choice, checkout=None, shard=False, *, protocol="gslt", check_program=None):
    keys = LOCAL_KEYS
    if protocol in ("evidence", *TASK_PROTOCOLS):
        from . import evidence
        require(not shard, "four-role experiment is local only")
        keys = evidence.KEYS
    directory.mkdir(parents=True, exist_ok=False)
    with TemporaryDirectory() as work:
        run, submit = uuid.uuid4().hex, None
        if shard:
            from failure_tests.chain_failure_tests import Run
            public = Run(checkout.resolve(), Path(work)).keys
            keys = dict(agent=public["iter"], helper=public["bridge"], owner=public["owner"])
            transport = TestShard(checkout)

            def submit(role, command, queue, uri, expected_term):
                return transport.submit(run, command, False, queue, role=role, keys=keys, uri=uri,
                                        fixture=Path(work), gslt=protocol == "gslt", learn=protocol == "learn",
                                        recover=protocol in ("recover", "parent", "compare"), expected_term=expected_term)
        header = dict(protocol=protocol, mode="shard" if shard else "reference",
                      run=run, keys=keys, choice=choice)
        helpers.append(directory / "trace.jsonl", header)
        report = execute(directory, header, submit=submit, check_program=check_program)
    require(verify(directory) == report, "trace replay disagrees with the original report")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--choice", choices=CHOICES)
    parser.add_argument("--if-checkout", type=Path, default=os.getenv("F1T3R_IF_CHECKOUT", ROOT.parent / "if"))
    parser.add_argument("--shard", action="store_true")
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    if args.verify and (args.shard or args.choice):
        parser.error("verify reads only the saved run")
    if not args.verify and args.choice is None:
        parser.error("choose the fixture owner's decision explicitly with --choice")
    result = verify(args.directory) if args.verify else drive(args.directory, args.choice,
                                                             args.if_checkout, args.shard)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
