"""Check that the bridge waits for a temporarily hidden owner supersede.

Use the reference reader, bridge and call journal. Replace the node, keys,
provider and publication. All state lives in a temporary directory.
"""
import argparse
from contextlib import redirect_stderr, redirect_stdout, suppress
from io import StringIO
import json
from multiprocessing import get_context
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace as Row
from unittest.mock import Mock, patch

from probe_held_restart import load, modules


class Unavailable(Exception):
    pass


class RpcError(Exception):
    pass


class EndPass(Exception):
    pass


def owner_can_target(checkout, records, bridge, node, deploy):
    """Exercise the owner's request check on the same observer. Never sign or send."""
    stubs = {"chain_llm": Row(records=records), "chain_llm.bridge": bridge,
             "f1r3fly.client": Mock(), "f1r3fly.crypto": Mock()}
    with patch.dict(sys.modules, stubs):
        owner = load("owner_record", checkout / "chain_llm/owner_record.py")
    with patch.object(records, "signing_parameters", return_value=(1, 2, 3)) as parameters:
        try:
            owner.prepare(node, "iter", records.supersede_record(deploy, "owner"))
        except SystemExit as error:
            parameters.assert_not_called()
            return str(error)
        parameters.assert_called_once()
        return "identified"


def trial(checkout, root, gap, mode, *, older_tip=False, remember_tip=False, poll_error=False,
          stop=None, early_save=False, height_timeout=None, source="canonical", release_timeout=False):
    records, bridge = modules(checkout)
    records.F1r3flyClientException = bridge.F1r3flyClientException = Unavailable
    bridge.DeployAdmissionRefused = Unavailable
    bridge.grpc.RpcError = RpcError
    node = Mock()
    records.connect = lambda _: node
    key = root / "placeholder"
    key.write_text("synthetic")
    args = Row(state_dir=root, signing_key_file=key, iter_public_key="iter", owner_public_key="owner",
               provider_url=None, provider_key_file=None, send_attempt_headers=False,
               node_grpc_address=None, start_height=1)
    rows = {"B": records.request_record("earlier", 1, b"{}"),
            "R": records.request_record("session", 1, b"{}"),
            "C": records.supersede_record("R", "owner"),
            "A": records.supersede_record("U", "automatic"),
            "S": records.request_record("session", 2, b"{}")}
    blocks = {}
    locations = {}
    pair = None
    release_test = source in ("held-only", "held-first", "closed-first")
    if source in ("left-first", "right-first"):
        pair = [records.request_record(session, 2, json.dumps({"session": session}).encode())
                for session in ("left", "right")]
    elif source in ("request-first", "other-first"):
        pair = [rows["S"], {"kind": "annotation"}]
    elif release_test:
        # A prior automatic release spent this step's allowance. No subsequent
        # tool call has ended the step. C closes R, but U is still unresolved.
        prior = dict(request="previous", decision="honoured", rule="within-bounds",
                     published=True, time=0)
        (root / "allowance.json").write_text(json.dumps(
            dict(sequence=3, step_ended=1, released=2, decisions={"previous": prior})))
        if source != "held-only":
            pair = [rows["A"], records.supersede_record("R", "automatic")]
    paired = "A" if release_test else "S"
    check_lookup = paired == "S" and pair is not None

    def add(height, parents, *deploys):
        name = f"{len(blocks) + 1:064x}"
        info = Row(blockNumber=height, blockHash=name, parentsHashList=parents)
        blocks[name] = Row(blockInfo=info, deploys=[])
        for deploy in deploys:
            locations[deploy] = name
            signer = "owner" if deploy == "C" else "iter"
            if deploy == "X":
                term = ('new reply(`rho:system:deployId`) in { reply!([0, 3]) }'
                        if source == "list" else "new cell in { cell!(0) }")
            else:
                term = records.record_term(rows[deploy])
            if deploy == "C" and source == "space":
                term = " " + term
            if deploy == "C" and source == "empty":
                term = ""  # hypothetical observer omits the source, not an empty on-chain program
            if deploy == "C" and source in ("map-first", "list-first"):
                term = term.removesuffix(" }") + " | deployId!([0, 3]) }"
            if deploy == paired and pair:
                # One fixed term. Only the order served by the observer changes.
                term = (records.record_term(pair[0]).removesuffix(" }") + " | deployId!("
                        + records.record_term(pair[1]).split("deployId!(", 1)[1])
            blocks[name].deploys.append(Row(sig=deploy, deployer=signer, errored=False, term=term))
        return name

    start = add(1, [])
    # With a long interval, a second request B shares R's block. Nothing
    # closes B. It must survive even if the reader advanced far beyond it.
    long_walk = mode in ("overlap", "advance")
    request = add(2, [start], "B", "R") if long_walk else add(2, [start], "R")
    height = 3 + (bridge.RESCAN_OVERLAP_BLOCKS if long_walk else 0)
    parent = request
    for h in range(3, height):
        parent = add(h, [parent])
    closure = add(height, [parent], "C")
    sibling = add(height, [parent], "X") if source in ("install", "list") else add(height, [parent])
    if mode == "held":
        # The bridge already has R in memory behind an unresolved U.
        # A releases U but C closes R. Only S should reach the provider.
        (root / "unresolved.json").write_text('["U"]')
        tip = add(height + 1, [closure, sibling], "A", "S")
    else:
        tip = add(height + 1, [closure, sibling], "S")

    faults = []

    def interrupt(error):
        if stop is not None:
            if instance.chain.newest_height != height + 1 or calls or node.send_deploy.called:
                raise AssertionError("expected to stop inside the walk before any effect")
            stop()
        if poll_error:
            faults.append(type(error).__name__)
            raise error

    def show(name):
        if (stop is not None or height_timeout) and node.show_block.call_count == 1:
            # After a write timeout the first lookup is in the retrying poll.
            seen = root / "highest_block_seen"
            before = int(seen.read_text())
            (root / "probe_before_walk").write_text(str(before))
            # Control only. Supply the missing write on the old bridge.
            # The repaired reader has already persisted this poll's tip.
            newest = instance.chain.newest_height
            if early_save and before < newest:
                bridge.write_durably(seen, str(newest).encode())
        if gap == "parent" and name == closure:
            interrupt(RpcError())
            raise Unavailable()
        return blocks[name]

    def status(deploy):
        pending = gap == "status" and deploy == "C"
        if pending:
            interrupt(Unavailable())
        return Row(state=records.DEPLOY_STATE_PENDING if pending else records.DEPLOY_STATE_FINALIZED,
                   latestBlockHash=bytes.fromhex(locations[deploy]))

    def data(deploy, block_hash):
        if block_hash != locations[deploy]:
            raise AssertionError("read outside the finalized block")
        if gap == "data" and deploy == "C":
            interrupt(TimeoutError())
            return Row(par=[])
        if deploy == "X":
            return Row(par=[[0, 3]]) if source == "list" else None
        if deploy == "C" and source in ("map-first", "list-first"):
            values = [rows[deploy], [0, 3]]
            return Row(par=values if source == "map-first" else values[::-1])
        if deploy == paired and pair:
            return Row(par=pair if source in ("left-first", "request-first", "held-first") else pair[::-1])
        return Row(par=[rows[deploy]])

    node.show_block.side_effect = show
    node.deploy_finalization_status.side_effect = status
    node.get_data_at_deploy_id.side_effect = data
    # A restart can republish an already saved response. Keep its synthetic ID.
    records.sign_record = lambda client, key, record: Row(
        sig=record["request"].encode(), SerializeToString=lambda: record["request"].encode())
    records.deploy_from_bytes = lambda data: Row(sig=data)
    records.wait_finalized = Mock()
    calls = []

    def provider(call_file, digest, deploy, session, attempt, body):
        calls.append((deploy, session, json.loads(body)) if check_lookup else deploy)
        call = json.loads(call_file.read_text())
        call.update(state="answered", status=200, response="e30=")
        call_file.write_text(json.dumps(call))
        return call

    def start_bridge():
        instance = bridge.Bridge(args)
        instance.call_provider = provider
        return instance

    def saved():
        return int((root / "next_height").read_text())

    def step(*, run_once=False):
        chain = instance.chain
        poll = chain.poll
        delivered = []
        complete = None  # No return from poll means even the previous complete flag is stale.

        def observe():
            nonlocal complete
            try:
                found = poll()
            finally:
                if remember_tip:
                    # Control only. Retain the tip even if a later read raises.
                    seen = root / "probe_tip"
                    required = int(seen.read_text()) if seen.exists() else 0
                    if chain.newest_height is None or chain.newest_height < required:
                        chain.complete = False
                    else:
                        seen.write_text(str(chain.newest_height))
            delivered.extend(d for d, _, _ in found)
            complete = chain.complete
            return found

        with patch.object(chain, "poll", observe):
            if run_once:
                # Exercise the real exception handler. End its loop at the first sleep.
                with patch.object(bridge.time, "sleep", side_effect=EndPass), suppress(EndPass):
                    instance.run()
                if len(faults) != 1 or chain.newest_height != height + 1:
                    raise AssertionError("expected one failure after seeing the tip")
            else:
                instance.serve_new_records()
        if not complete and (node.send_deploy.called or instance.allowance["decisions"] != initial_decisions):
            raise AssertionError("published a reply or decided a release during the gap")
        if check_lookup:
            named = records.read_record(node, "S", locations["S"])
            lookup = None if named is None else (named.get("kind"), named.get("session"))
            return "".join(delivered), complete, saved(), lookup, owner_can_target(
                checkout, records, bridge, node, "S"), list(calls)
        return ("".join(delivered), complete, chain.unserved_blocks,
                chain.next_height, saved(), "".join(calls))

    instance = start_bridge()
    initial_decisions = instance.allowance["decisions"].copy()
    try:
        if mode == "resume":
            # The child stopped before poll returned. Only its files survive.
            node.last_finalized_block.return_value = blocks[request if older_tip else tip]
            after_restart = step()
            node.last_finalized_block.return_value = blocks[tip]
            return after_restart, step()
        node.last_finalized_block.return_value = blocks[request if mode == "held" else start]
        instance.serve_new_records()
        if saved() != (3 if mode == "held" else 2) or calls:
            raise AssertionError("expected a clean first poll")
        if mode == "held" and "R" not in instance.requests:
            raise AssertionError("missing held request")
        if mode == "claimed":
            instance.response_for("R", rows["R"])
            calls.clear()
        node.last_finalized_block.return_value = blocks[tip]
        if height_timeout:
            # Deliver one filesystem timeout to the real catch loop. The
            # replacement may already have succeeded when the error arrives.
            replace = os.replace
            seen = root / "highest_block_seen"

            def timeout(source, target):
                if target != seen or faults:
                    return replace(source, target)
                if height_timeout == "after":
                    replace(source, target)
                faults.append("height")
                raise TimeoutError("synthetic height write timeout")

            with patch.object(os, "replace", side_effect=timeout):
                failed = step(run_once=True)
            if failed[4:] != (2, "") or node.show_block.called:
                raise AssertionError("expected timeout before the first parent")
            if int(seen.read_text()) != (1 if height_timeout == "before" else 4):
                raise AssertionError("timeout did not straddle the height replacement")
            # Storage works again. Retry at 4 with a missing parent, or
            # go straight to a complete scan of the older prefix at 2.
            if gap is None:
                node.last_finalized_block.return_value = blocks[request]
        first = step(run_once=poll_error)
        if height_timeout:
            before = int((root / "probe_before_walk").read_text())
            persisted = int(seen.read_text())
        if mode == "restart" or long_walk:
            instance.lock.close()
            if mode == "advance":
                # Negative control only, in this temporary state directory.
                (root / "next_height").write_text(str(first[3]))
            instance = start_bridge()
        if older_tip:
            # The same node now reports only the ancestor containing R.
            # A complete scan through 2 cannot account for the gap at 3.
            node.last_finalized_block.return_value = blocks[request]
        repeated = step()
        if mode == "held" and (instance.unresolved != {"U"} or "R" not in instance.requests):
            raise AssertionError("lost the hold during a partial read")
        gap = None
        if source == "empty":
            # The observer now serves C in full. A prematurely settled block
            # will never be queried for C, even after its source is visible.
            blocks[closure].deploys[0].term = records.record_term(rows["C"])
        node.last_finalized_block.return_value = blocks[tip]
        if release_test:
            # Lose either the finalization response or the process after
            # publication. Read the same block in reverse order on restart.
            if release_timeout:
                with patch.object(records, "wait_finalized", side_effect=TimeoutError) as wait, suppress(TimeoutError):
                    step()
                wait.assert_called_once()
            else:
                step()
            saved_decision = json.loads((root / "allowance.json").read_text())["decisions"]["A"]
            if bool(saved_decision.get("published")) == release_timeout:
                raise AssertionError("missed the release interruption")
            instance.lock.close()
            if pair:
                pair.reverse()
            instance = start_bridge()
            # Attribute a resend to the record that triggered it, even if
            # the bytes on disk still name the original target.
            release = instance.automatic_release
            retries = []

            def observe_release(deploy, target):
                before = node.send_deploy.call_count
                result = release(deploy, target)
                if node.send_deploy.call_count != before:
                    retries.append(target)
                return result

            with patch.object(instance, "automatic_release", observe_release):
                rescanned = step()
                instance.chain = instance.reader_from_saved_height()
                if step() != rescanned:
                    raise AssertionError("rescan changed the result")
            decision = instance.allowance["decisions"]["A"]
            sends = [call.args[0].sig.decode() for call in node.send_deploy.call_args_list]
            return (rescanned, sorted(instance.unresolved), decision == dict(saved_decision, published=True),
                    decision["request"], decision["decision"], decision["rule"], sends, retries)
        restored = step()
        if mode == "held":
            decision = instance.allowance["decisions"]["A"]
            if (decision["rule"] != "within-bounds" or not decision["published"]
                    or instance.unresolved or node.send_deploy.call_count != 2):
                raise AssertionError("expected one release and one response after recovery")
        if height_timeout:
            return before, persisted, first, repeated, restored
        return first, repeated, restored
    finally:
        instance.lock.close()


def check_record_source(checkout):
    """Can the reader pass an unrelated install while still seeing the owner's closure?"""
    failures = 0
    full = ("RCS", True, 0, 5, 5, "S")
    quiet = ("", True, 0, 5, 5, "S")
    partial = ("RS", False, 0, 3, 2, "")
    for source, gap in (("canonical", None), ("install", None), ("install", "data"),
                        ("list", None), ("list", "data"), ("space", None), ("empty", None), ("empty", "data")):
        with TemporaryDirectory() as tmp, redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            result = trial(checkout, Path(tmp), gap, "reference", source=source)
        expected = (partial, partial, full) if gap else (full, quiet, quiet)
        ok = result == expected
        print("PASS" if ok else "FAIL", source, gap, result)
        failures += int(not ok)
    return int(bool(failures))


def check_multiple_values(checkout):
    """One hypothetical owner deploy stores both a supersede and a list.

    Require the same effect in either enumeration order. A reader can
    withhold the batch for ambiguity or see the closure and send S.
    """
    outcomes = []
    for source in ("map-first", "list-first"):
        with TemporaryDirectory() as tmp, redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            result = trial(checkout, Path(tmp), None, "reference", source=source)
        print(source, result)
        outcomes.append([(poll[1], *poll[4:]) for poll in result])
    return int(outcomes[0] != outcomes[1] or any(
        poll not in ((False, 2, ""), (True, 5, "S")) for poll in outcomes[0]))


def check_request_pair(checkout, *, single=False):
    """A pair has no unique request. A lone request must remain identifiable if sent."""
    failed = False
    orders = ("request-first", "other-first") if single else ("left-first", "right-first")
    for order in orders:
        with TemporaryDirectory() as tmp, redirect_stdout(StringIO()), redirect_stderr(StringIO()) as errors:
            polls = trial(checkout, Path(tmp), None, "reference", source=order)
        first = "RCSS" if single else "RC"
        diagnostics = errors.getvalue().splitlines()
        ok = not diagnostics if single else (
            len(diagnostics) == 1 and "deploy S" in diagnostics[0] and "height 4" in diagnostics[0]
            and "request" in diagnostics[0] and not any(name in diagnostics[0] for name in ("left", "right")))
        for expected, (rows, complete, saved, lookup, owner, calls) in zip((first, "", ""), polls, strict=True):
            ok &= (rows, complete, saved) == (expected, True, 5)
            if single:
                ok &= lookup == ("request", "session") and owner == "identified" and calls == [("S", "session", {})]
            else:
                ok &= lookup is None and owner != "identified" and not calls
        print("PASS" if ok else "FAIL", order, diagnostics,
              "(rows, complete, saved height, lookup, owner, cumulative calls)", polls)
        failed |= not ok
    return int(failed)


def check_release_pair(checkout):
    """A decision naming closed R cannot release held U. The step's allowance is spent."""
    failed = False
    for order in ("held-only", "held-first", "closed-first"):
        decision = ("R", "honoured", "not-held") if order == "closed-first" else ("U", "refused", "one-per-step")
        rows = "RCAS" if order == "held-only" else "RCAAS"
        for timeout in (False, True):
            with TemporaryDirectory() as tmp, redirect_stdout(StringIO()), redirect_stderr(StringIO()) as warnings:
                result = trial(checkout, Path(tmp), "data", "held", source=order, release_timeout=timeout)
            sends = [decision[0]] * (2 if timeout else 1)
            ok = result == ((rows, True, 0, 5, 5, ""), ["U"], True, *decision, sends, sends[1:])
            # Once per process, even when we repeat the restarted scan.
            other = "U" if decision[0] == "R" else "R"
            warning = f"deploy A holds a second supersede record, naming request {other}."
            count = warnings.getvalue().count(warning)
            ok &= count == (0 if order == "held-only" else 2 - int(timeout))
            print("PASS" if ok else "FAIL", order, "timeout" if timeout else "published",
                  "(rescan, unresolved, saved decision reused, target, decision, rule, sends, triggers)", result,
                  "warnings", count)
            failed |= not ok
    return int(failed)


def check_older_tip(checkout, *, poll_error=False):
    failures = 0
    for gap in ("parent", "status", "data"):
        for mode in ("reference", "restart"):
            for control in (False, True):
                with TemporaryDirectory() as tmp, redirect_stdout(StringIO()), redirect_stderr(StringIO()):
                    result = trial(checkout, Path(tmp), gap, mode, older_tip=True, remember_tip=control,
                                   poll_error=poll_error)
                first, older, restored = result
                ok = (not first[1] and first[4:] == older[4:] == (2, "")
                      and restored[1] and restored[4:] == (5, "S"))
                print("PASS" if ok else "FAIL", gap, mode, "control" if control else "bridge", result)
                failures += int(not ok)
    return int(bool(failures))


def check_height_timeout(checkout):
    failures = 0
    retreat = ("R", True, 0, 3, 2, "")
    partial = ("RS", False, 1, 2, 2, "")
    full = ("RCS", True, 0, 5, 5, "S")
    for gap in (None, "parent"):
        for when in ("before", "after"):
            for mode in ("reference", "restart"):
                with TemporaryDirectory() as tmp, redirect_stdout(StringIO()), redirect_stderr(StringIO()):
                    before, saved, first, older, restored = trial(
                        checkout, Path(tmp), gap, mode, older_tip=True, height_timeout=when)
                # The running bridge can hold R in memory even with a stale
                # file. Require the saved maximum independently of the calls.
                ok = (before == saved == 4 and first == (partial if gap else retreat)
                      and older == retreat and restored == full)
                print("PASS" if ok else "FAIL", when, "replace", "retry-tip=4" if gap else "retry-tip=2",
                      mode, f"before={before} highest={saved}", first, older, restored)
                failures += int(not ok)
    return int(bool(failures))


def exit_poll():
    # Called only by the disposable child. Skip all handlers and finally blocks.
    os._exit(23)


def check_poll_exit(checkout):
    failures = 0
    for gap in ("parent", "status", "data"):
        for label, retreat, early in (("same-tip", False, False), ("older-tip", True, False),
                                      ("early-save", True, True)):
            with TemporaryDirectory() as tmp, redirect_stdout(StringIO()), redirect_stderr(StringIO()):
                root = Path(tmp)
                child = get_context("spawn").Process(target=trial, args=(checkout, root, gap, "reference"),
                                                      kwargs=dict(stop=exit_poll, early_save=early))
                child.start()
                child.join(15)
                if child.is_alive():
                    child.terminate()
                    child.join()
                if child.exitcode != 23:
                    raise AssertionError(f"missed {gap} exit inside poll: {child.exitcode}")
                child.close()
                before = int((root / "probe_before_walk").read_text())
                highest = int((root / "highest_block_seen").read_text())
                saved = int((root / "next_height").read_text())
                if early and highest != 4:
                    raise AssertionError("control did not save the observed height before the walk")
                if saved != 2 or any((root / "calls").iterdir()):
                    raise AssertionError("checkpoint advanced or call claimed before restart")
                first, restored = trial(checkout, root, None, "resume", older_tip=retreat)
            full = ("RCS", True, 0, 5, 5, "S")
            if retreat:
                ok = ((early or before == 4) and highest == 4
                      and first == ("R", True, 0, 3, 2, "") and restored == full)
            else:
                ok = first == full and restored == ("", True, 0, 5, 5, "S")
            print("PASS" if ok else "FAIL", gap, label, f"before={before} highest={highest} saved={saved}",
                  first, restored)
            failures += int(not ok)
    return int(bool(failures))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--if-checkout", type=Path, default=Path(__file__).resolve().parents[2] / "if")
    scenario = parser.add_mutually_exclusive_group()
    scenario.add_argument("--record-source", action="store_true",
                          help="compare generated, reformatted and unavailable source with an unrelated install")
    scenario.add_argument("--multiple-values", action="store_true",
                          help="compare both orders of a supersede and a list at one deploy ID")
    scenario.add_argument("--request-pair", action="store_true",
                          help="require two requests at one deploy ID to be withheld in either order")
    scenario.add_argument("--request-lookup", action="store_true",
                          help="compare lookup and dispatch for one request beside an unrelated map")
    scenario.add_argument("--release-pair", action="store_true",
                          help="keep the step bound when two automatic supersedes share a deploy")
    scenario.add_argument("--older-tip", action="store_true",
                          help="fall behind after a partial poll")
    scenario.add_argument("--poll-error", action="store_true",
                          help="fall behind after a poll raises during the walk (complete=None)")
    scenario.add_argument("--poll-exit", action="store_true",
                          help="restart from disk after a process exits during the walk")
    scenario.add_argument("--height-timeout", action="store_true",
                          help="time out once while replacing the highest block file, then restore storage")
    args = parser.parse_args()
    if args.request_pair or args.request_lookup:
        return check_request_pair(args.if_checkout, single=args.request_lookup)
    if args.release_pair:
        return check_release_pair(args.if_checkout)
    full = ("RCS", True, 0, 5, 5, "S")
    quiet = ("", True, 0, 5, 5, "S")
    print("Each poll shows (rows, complete, unserved, reader next height, saved height, cumulative calls)")
    if args.record_source:
        return check_record_source(args.if_checkout)
    if args.multiple_values:
        return check_multiple_values(args.if_checkout)
    if args.poll_exit:
        return check_poll_exit(args.if_checkout)
    if args.height_timeout:
        return check_height_timeout(args.if_checkout)
    if args.older_tip or args.poll_error:
        return check_older_tip(args.if_checkout, poll_error=args.poll_error)

    cases = [("none", "reference"), ("parent", "claimed")]
    cases.extend((gap, mode) for gap in ("parent", "status", "data")
                 for mode in ("reference", "restart", "held"))
    cases.extend((gap, mode) for gap in ("status", "data") for mode in ("overlap", "advance"))
    _, bridge = modules(args.if_checkout)
    height = 3 + bridge.RESCAN_OVERLAP_BLOCKS
    resume = height + 2
    for gap, mode in cases:
        with TemporaryDirectory() as tmp, redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            result = trial(args.if_checkout, Path(tmp), gap, mode)
        missing, floor = (1, 2) if gap == "parent" else (0, 3)
        partial = ("RS", False, missing, floor, 2, "")
        if gap == "none":
            expected = full, quiet, quiet
        elif mode == "held":
            # Only the first reader has already delivered R.
            expected = (("AS", False, missing, 3, 3, ""), ("RAS", False, missing, 3, 3, ""),
                        ("RCAS", True, 0, 5, 5, "S"))
        elif mode in ("overlap", "advance"):
            first = ("BRS", False, 0, height, 2, "")
            if mode == "advance":
                expected = (first, ("S", False, 0, height, height, ""),
                            ("CS", True, 0, resume, resume, "S"))
            else:
                expected = first, first, ("BRCS", True, 0, resume, resume, "BS")
        else:
            expected = partial, partial, full
        print(gap, mode, result)
        if result != expected:
            raise AssertionError(f"trace changed, expected {expected}")


if __name__ == "__main__":
    raise SystemExit(main())
