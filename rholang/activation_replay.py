"""Recheck an MM2 activation run from the host's three saved records.

The two Activate calls have the same signer and term. Their queue assignment
comes from the submission journal. This checks consistency of saved evidence
offline, without contacting readers, loading private keys or sending anything.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from . import activation_race, gslt, learn, trial_collection
from .bound import unique
from .probe import require
from .protocol import check_receipt


class _StoppedBatch(Exception):
    """Stop before the adapter consumes any part of the final batch."""

    def __init__(self, queues):
        super().__init__("incomplete batch")
        self.queues = queues


def _check_trial_batch(prefix, requests, results, queues, run, uri, *, checked):
    """Bound what the settled replies can claim without deciding any pending call."""
    # The scenario has checked each preceding Reviewed and Trials receipt.
    # Only the duplicate Replace batch starts with slots already filled.
    slots = {}
    for row in reversed(prefix):
        receipt, = row["raw"]["views"]["observer"]["receipts"]
        if receipt["kind"] == "Trials":
            snapshot, slots = receipt["details"][1]
            break
        if receipt["kind"] == "Reviewed":
            snapshot = receipt["state"]
            break
    else:
        raise ValueError("no preceding trial snapshot")

    facts, _, (ticket, _, _) = snapshot
    current = {gslt.Call(["Trial", ticket, mode]).term(run, uri): mode for mode in learn.MODES}
    hear = gslt.Call(["Event", trial_collection.COUNT_EVENT]).term(run, uri)
    # A pending view may predate a competing writer's verdict. An expired
    # deploy cannot supply a slot or account for a duplicate or cancellation.
    possible = Counter(req["term"] for req, item in zip(requests, queues, strict=True)
                       if item["state"] != "DEPLOY_STATE_EXPIRED")
    available = set(slots) | {current[term] for term in possible if term in current}
    for request, raw, item in zip(requests, results, queues, strict=True):
        if "receipt_kind" not in item:
            continue
        reply, = raw["views"]["observer"]["receipts"]
        require(reply["effect"] == ["Quiet"], "unexpected effect in trial batch")
        term = request["term"]
        if request["role"] == "agent":
            require(term == hear, "wrong competing event")
            cleared = None
            if checked:
                # A Keep polled while pending may appear in the book taken
                # by Hear. Its own receipt is still missing.
                keep = gslt.Call(["Trial", ticket, "Keep"]).term(run, uri)
                choices = [[snapshot, {}]]
                if possible[keep]:
                    writer, = [r["deploy"] for req, r in zip(requests, results) if req["term"] == keep]
                    result = [activation_race.OPEN_ANSWER, ["RunTool", facts[2][1], "Open"]]
                    choices.append([snapshot, {"Keep": [writer, result]}])
                require(reply["details"] in [["Cleared", record] for record in choices],
                        "impossible record at cancellation")
                cleared = reply["details"][1]
                item.update(ticket=ticket, removed=list(cleared[1]))
            trial_collection.check_hear(reply, facts, cleared=cleared)
            continue
        mode = current.get(term)
        if reply["kind"] == "Ignored":
            if mode is None:
                # The only stale writer in this schedule requests Replace
                # on the previous proposal with the very same clauses.
                prior = [row["raw"]["deploy"] for row in prefix
                         if row["raw"]["views"]["observer"]["receipts"][0]["kind"] == "Reviewed"]
                require(len(prior) >= 2 and term == gslt.Call(["Trial", prior[-2], "Replace"]).term(run, uri),
                        "unknown stale trial")
                ref, mode, reason = prior[-2], "Replace", ["Other", ticket]
            elif possible[term] > 1:
                winner, = [r["deploy"] for r in results if r["deploy"] != raw["deploy"]]
                ref, reason = ticket, ["Duplicate", ticket, winner]
            else:
                require(possible[hear], "unexplained ignored trial")
                ref, reason = ticket, ["Closed"]
            trial_collection.ignored((reply, raw["deploy"]), ref, mode, reason,
                                     "unexplained ignored trial", checked=checked)
            if checked:
                item.update(ticket=ref, mode=mode, check=reason)
            continue
        require(request["role"] == "runner" and mode is not None and mode not in slots
                and reply["kind"] in ("Stored", "Complete")
                and reply["details"][:3] == [ticket, mode, raw["deploy"]], "unrelated trial receipt")
        trial_collection.trial_slot((reply, raw["deploy"]), ticket, mode, facts[2][1], checked=checked)
        item["mode"] = mode
        if checked:
            item.update(ticket=ticket, check=reply["details"][3])
        if reply["kind"] == "Complete":
            require(available == set(learn.MODES), "missing mode for completion")
        else:
            require(len(slots) + 1 < len(learn.MODES), "last slot must complete")
    require(sum(item.get("receipt_kind") == "Complete" for item in queues) <= 1, "duplicate completion")


def _check_row_batch(prefix, requests, results, queues, run, uri, *, split_c):
    """Check each surviving row against the current ticket and any earlier c admission."""
    from . import ordered_rows

    claim = None
    for record in reversed(prefix):
        reply, = record["raw"]["views"]["observer"]["receipts"]
        if reply["kind"] == "Admitted":
            claim = record["raw"]["deploy"]
        if reply["kind"] == "Begun":
            ticket, _, program, _ = reply["state"][2]
            break
    else:
        raise ValueError("no preceding Open evaluation")
    commands = {k: ["CheckRow", ticket, k] for k in ordered_rows.TABLE}
    if split_c:
        commands["c"] = ["FinishRow", ticket, "c", claim] if claim else ["AdmitRow", ticket, "c"]
    terms = {gslt.Call(command).term(run, uri): key for key, command in commands.items()}
    for request, raw, item in zip(requests, results, queues, strict=True):
        key = terms.pop(request["term"], None)
        require(key and request["role"] == "runner", "unexpected row request")
        if "receipt_kind" in item:
            receipt, = raw["views"]["observer"]["receipts"]
            item.update(ticket=ticket, key=key)
            if commands[key][0] == "AdmitRow":
                kind, details = "Admitted", [ticket, key, raw["deploy"]]
                item.update(admission=raw["deploy"])
            else:
                entry = [raw["deploy"], ordered_rows.verdict(program, key)]
                kind, details = "Checked", [ticket, key, entry]
                item.update(writer=raw["deploy"])
                if commands[key][0] == "FinishRow":
                    details.insert(2, claim)
                    item.update(admission=claim)
            check_receipt(receipt, dict(run=run, kind=kind, effect=["Quiet"], details=details))


def _last_batch(requests, results, keys, run, prefix):
    """Check individual observations only. No joint outcome or successor is inferred."""
    earlier_blocks = {row["raw"]["views"]["observer"]["block"] for row in prefix}
    queues = []
    for request, raw in zip(requests, results, strict=True):
        deploy, views = raw["deploy"], raw["views"]
        require(raw["queue"] == request["queue"], "wrong submission queue")
        require(set(views) == set(activation_race.READERS), "incomplete reader set")
        state = views["observer"]["state"]
        item = dict(queue=request["queue"], state=state)
        if state in ("DEPLOY_STATE_PENDING", "DEPLOY_STATE_EXPIRED"):
            # observe() reads neither the block nor a receipt in these states.
            require(all(v == dict(deploy=deploy, state=state) for v in views.values()),
                    "contradictory evidence for unsettled deploy")
        else:
            receipt = activation_race.agreed(raw, keys[request["role"]], request["term"], run,
                                             earlier_blocks=earlier_blocks)
            item["receipt_kind"] = receipt["kind"]
        queues.append(item)
    require(any("receipt_kind" not in q for q in queues), "expected a missing verdict")
    return queues


def verify(directory):
    return _replay(directory, stopped=False)


def diagnose(directory):
    """Account for a refused run with one or more pending or expired final submissions."""
    return _replay(directory, stopped=True)


def _replay(directory, *, stopped):
    def lines(name):
        with (directory / name).open() as source:
            for line in source:
                yield json.loads(line, object_pairs_hook=unique)

    outcome = json.loads((directory / "result.json").read_text(), object_pairs_hook=unique)
    if stopped:
        require("refused" in outcome and "result" not in outcome, "need a refused run")
    else:
        require("result" in outcome and "refused" not in outcome, "need a completed run")
    # Concurrent workers can interleave their lines. Preserve order within each submission.
    journal = defaultdict(list)
    for entry in lines("sent.jsonl"):
        slot = entry["batch"], entry["queue"]
        journal[slot].append((entry["stage"], entry["role"], entry["deploy"]))

    trace = list(lines("trace.jsonl"))
    keys = {}
    for row in trace:
        require("raw" in row and "failed" not in row["raw"], "incomplete submission")
        # The installation binds all public signers. A pending view
        # has only the deploy ID and state, so it cannot supply a signer.
        view = row["raw"]["views"]["observer"]
        if "signer" in view:
            keys.setdefault(row["role"], view["signer"])

    first = trace[0]["raw"]["views"]["observer"]
    installation = first["receipts"][0]
    slotted = (*activation_race.SERIAL_MODELS, *activation_race.NINE_ROLE_MODELS)
    if stopped and outcome["scenario"] in slotted and "slots" in installation:
        # The last reader may never have submitted. Recover its public
        # identity from Installed, then check the complete rendered term
        # and receipt against all four readers before accepting the prefix.
        slots = installation["slots"]
        require(isinstance(slots, dict) and all(isinstance(v, str) for v in slots.values())
                and all(slots.get(role) == signer for role, signer in keys.items()), "inconsistent model slots")
        keys = slots
    run = installation["run"] if stopped else outcome["result"]["run"]
    records = iter(trace)
    number = 0

    def replay(batch):
        nonlocal number
        number += 1
        results = []
        for request in batch:
            queue, role = request["queue"], request["role"]
            row = next(records, None)
            require(row and (row["batch"], row["batch_size"], row["queue"], row["role"])
                    == (number, len(batch), queue, role), f"wrong trace at batch {number} queue {queue}")
            raw = row["raw"]
            expected = [(stage, role, raw["deploy"]) for stage in ("prepared", "accepted")]
            require(journal.pop((number, queue), None) == expected,
                    f"journal mismatch at batch {number} queue {queue}")
            results.append(raw)
        if stopped and number == trace[-1]["batch"]:
            # Reaching this callback means every earlier batch passed the scenario checks.
            prefix = trace[:-len(batch)]
            queues = _last_batch(batch, results, keys, run, prefix)
            if outcome["scenario"] == "HandoverLast" and len(batch) > 1:
                from .handover_race import check_stopped_pair
                check_stopped_pair(run, prefix, results, queues)
            elif outcome["scenario"] in activation_race.TRIAL_SCENARIOS and len(batch) > 1:
                _check_trial_batch(prefix, batch, results, queues, run, installation["uri"],
                                   checked=outcome["scenario"] == "TrialCheck")
            elif outcome["scenario"] in activation_race.ROW_SCENARIOS and len(batch) > 1:
                _check_row_batch(prefix, batch, results, queues, run, installation["uri"],
                                 split_c=outcome["scenario"] == "SlotAdmission")
            else:
                require(all(q.get("receipt_kind") not in ("Stored", "Complete") for q in queues),
                        "unexpected trial receipt")
            raise _StoppedBatch(queues)
        return results

    try:
        # Select one exact installation. All four readers still have to
        # confirm its term, including when checking a stopped history.
        result = activation_race.exercise(run, keys, outcome["scenario"], replay,
                                          replay_installation_hash=first["term_sha256"])
    except _StoppedBatch as stop:
        prefix = trace[:-len(stop.queues)]
        counts = Counter(row["raw"]["views"]["observer"]["receipts"][0]["kind"] for row in prefix)
        result = dict(status="incomplete", scenario=outcome["scenario"], last_complete_batch=number - 1,
                      checked_deploys=len(prefix), prefix_receipts=dict(counts), stopped_batch=number,
                      queues=stop.queues)
    else:
        require(not stopped, "refused run continued beyond the scenario")
        try:
            check_receipt(outcome["result"], result)
        except ValueError as error:
            raise ValueError("replayed result differs from host summary") from error
    require(next(records, None) is None and not journal, "extra trace or journal entries")
    ids = {row["raw"]["deploy"] for row in trace}
    require(len(ids) == len(trace) and all(ids), "duplicate or missing deploy ID")
    require(set(outcome["lifecycle"]) == ids, "lifecycle IDs differ from submitted IDs")
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--stopped", action="store_true",
                        help="describe a refused run with missing verdicts and exit 1")
    args = parser.parse_args(argv)
    try:
        if args.stopped:
            print(json.dumps(diagnose(args.directory), indent=2))
            raise SystemExit(1)
        checked = verify(args.directory)
    except (OSError, ValueError, KeyError, TypeError, IndexError) as error:
        parser.error(f"cannot verify run ({error})")
    if checked["scenario"] == "HandoverLast":
        print(f"{checked['observations']} deploys checked, Replace at transfer: {checked['at_transfer']}")
    elif checked["scenario"] in activation_race.ROW_SCENARIOS:
        print(f"{checked['observations']} deploys checked, lessons c and d and a complete Open pass")
    elif checked["scenario"] == "PendingCall":
        print(f"{checked['observations']} deploys checked, question {checked['question']} completed once "
              f"through queue {checked['queue']}, repair awaiting the owner")
    elif checked["scenario"] == "ModelRepairTurn":
        print(f"{checked['observations']} deploys checked, {checked['turns']} confirmed turns through Pause")
    elif checked["scenario"] == "ModelRepairCold":
        print(f"{checked['observations']} deploys checked, both requests matched in {checked['reads']} cold reads")
    elif checked["scenario"] == "ModelSpendRelease":
        print(f"{checked['observations']} deploys checked, question 35 matched in {checked['reads']} reads, "
              "second NoReply held")
    elif checked["scenario"] in activation_race.ROUTE_MODELS:
        print(f"{checked['observations']} deploys checked, journal and both earlier requests matched "
              f"in {checked['reads']} reads, question 43 open")
    elif checked["scenario"] in activation_race.RECHECK_MODELS:
        print(f"{checked['observations']} deploys checked, both requests matched in {checked['reads']} reads, "
              f"late 37 recorded, question 38 {checked['outcome']}")
    elif checked["scenario"] == "ModelSpendPageStop":
        print(f"{checked['observations']} deploys checked, question 37 matched for {checked['winner']} "
              f"in {checked['reads']} reads, clientB stopped on read {checked['loser_reads']}")
    elif checked["scenario"] in ("ModelSpendRace", "ModelSpendPageRace"):
        print(f"{checked['observations']} deploys checked, question 37 matched for {checked['winner']} "
              f"through queue {checked['queue']}, {checked['reads']} reads per client")
    elif checked["scenario"] in activation_race.RESTART_MODELS:
        print(f"{checked['observations']} deploys checked, two fresh grants, successor {checked['outcome']}")
    elif checked["scenario"] == "ModelPastResume":
        print(f"{checked['observations']} deploys checked, resumed position {checked['position']} "
              f"with {checked['retained']} saved pages and matched both cold requests")
    elif checked["scenario"] == "ModelPastPair":
        print(f"{checked['observations']} deploys checked, both reads recovered the same two model requests")
    elif checked["scenario"] in ("ModelPast", "ModelSends"):
        print(f"{checked['observations']} deploys checked, recovered {checked['request_bytes']} request bytes "
              f"from the Note and {checked['pages']} pages")
    elif checked["scenario"] in activation_race.RELEASE_MODELS:
        print(f"{checked['observations']} deploys checked, one scripted release recovered through a new Note")
    elif checked["scenario"] == "ModelBuffered":
        print(f"{checked['observations']} deploys checked, two scripted confirmations and the following Ask")
    elif checked["scenario"] in activation_race.USE_SCENARIOS:
        print(f"{checked['observations']} deploys checked, Open augmented and three tool results compared")
    elif checked["scenario"] in activation_race.DRAFT_SCENARIOS:
        print(f"{checked['observations']} deploys checked, Open and Attention adopted and used")
    else:
        print(f"{checked['observations']} deploys checked, {checked['winner']} through queue {checked['queue']}")


if __name__ == "__main__":
    main()
