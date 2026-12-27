"""Runs Codex's activation race (rholang/activation_race.py) on the separate test shard.

The adapter builds the unsigned terms and checks the results. This script is the host it asks for: it signs
each term with the key of its role, sends the deploys of one batch at the same wall-clock moment through
the queues the adapter names, reads every deploy from all three validators and the observer, and keeps
every observation and the validators' lifecycle lines. Nothing is dispatched outside the shard.

Usage, from the repository root, with the test shard healthy:
    python3 -B failure_tests/activation_race_host.py Keep|Activate|Race|Trials DIRECTORY [--if-checkout ../if]

DIRECTORY must not exist. It receives the two new role keys, sent.jsonl (each deploy ID, written as
"prepared" before the send and "accepted" after the queue's answer), trace.jsonl (the raw result of every
submission, written before it is interpreted; for a failed submission with a prepared ID a second line with
the outcome read again; and any journal line that could not be read) and result.json (the adapter's result or
its refusal, and for every deploy the lifecycle events the validators logged and the logs not read).
A batch with a failed submission is refused after all of its submissions are recorded. A refused batch
may have changed the controller: read trace.jsonl before concluding anything about grants.
"""
import argparse
import json
import os
import subprocess
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from rholang import activation_race  # noqa: E402

READERS = activation_race.READERS


def image(directory, checkout, arguments, stdin=None):
    command = ["docker", "run", "--rm", "-i", "--pull=never", "--network", "host", "--cap-drop=ALL",
               "-u", f"{os.getuid()}:{os.getgid()}", "-e", "HOME=/tmp",
               "-v", f"{checkout / 'chain_llm'}:/if/chain_llm:ro", "-v", f"{ROOT}:/probe:ro",
               "-v", f"{ROOT / 'failure_tests'}:/tests:ro", "-v", f"{ROOT / 'test_shard/upstream/docker'}:/upstream:ro",
               "-v", f"{directory}:/fixture", "-w", "/probe", "--entrypoint", "python", "if-iter", "-B",
               "/tests/activation_race_in_image.py"] + arguments
    done = subprocess.run(command, input=stdin, text=True, capture_output=True, timeout=600)
    if done.returncode != 0:
        raise RuntimeError(f"{arguments[0]} failed: {done.stderr[-800:]}")
    return json.loads(done.stdout)


def lifecycle(deploy_id, since):
    """The validators' lifecycle events for one deploy, and the validators whose log could not be read."""
    events, unread = [], []
    for number in (1, 2, 3):
        logs = subprocess.run(["docker", "logs", "--since", since, f"test.validator{number}"],
                              capture_output=True, text=True, errors="replace")
        if logs.returncode != 0:
            unread.append(f"validator{number}")
            continue
        for line in (logs.stdout + logs.stderr).splitlines():
            if deploy_id in line and "deploy_lifecycle" in line:
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
                events.append((entry.get("timestamp", "")[11:23], number, entry.get("event"),
                               entry.get("block_number") or entry.get("next_block"), bool(entry.get("retry"))))
    return {"events": [f"{at} v{number} {event} {height or ''}{' retry' if retry else ''}".strip()
                       for at, number, event, height, retry in sorted(events)], "unread": unread}


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("scenario", choices=("Keep", "Activate", "Race", "Trials"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("--if-checkout", type=Path, default=ROOT.parent / "if")
    arguments = parser.parse_args()
    directory, checkout = arguments.directory.resolve(), arguments.if_checkout.resolve()
    directory.mkdir(parents=True)
    since = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    keys = image(directory, checkout, ["keys"])
    trace = open(directory / "trace.jsonl", "w")
    sent = []

    batches = [0]

    def journal(batch_number):
        """Per queue, every ID written for it with its last stage; and the journal lines that could not be read."""
        path, known, damaged = directory / "sent.jsonl", {}, []
        for line in path.read_text().splitlines() if path.exists() else []:
            try:
                entry = json.loads(line)
                if entry["batch"] == batch_number:
                    known.setdefault(entry["queue"], {})[entry["deploy"]] = entry["stage"]
            except (ValueError, KeyError, TypeError):
                damaged.append(line[:200])
        return known, damaged

    def submit(batch):
        batches[0] += 1
        number = batches[0]
        send_at = time.time() + 15  # every container of the batch has signed well before this

        def one(request):  # a failure of one submission is that submission's record, not the batch's
            try:
                return image(directory, checkout, ["submit"], json.dumps(dict(request, send_at=send_at, batch=number)))
            except Exception as error:
                return {"queue": request["queue"], "failed": f"{type(error).__name__}: {str(error)[:600]}"}
        with ThreadPoolExecutor(len(batch)) as pool:
            results = list(pool.map(one, batch))
        # Every raw result is saved before anything in it is interpreted.
        for request, result in zip(batch, results):
            trace.write(json.dumps({"raw": result, "role": request["role"], "queue": request["queue"],
                                    "batch": number, "batch_size": len(batch)}) + "\n")
        trace.flush()
        known, damaged = journal(number)
        if damaged:
            trace.write(json.dumps({"batch": number, "damaged_journal_lines": damaged}) + "\n")
            trace.flush()
        conflicts = {queue: ids for queue, ids in known.items() if len(ids) > 1}
        for request, result in zip(batch, results):
            ids = known.get(request["queue"], {})
            if "failed" in result and ids:
                # IDs were prepared for this queue. Whether the queue accepted one may be unknown, so each is
                # read again and nothing is sent again. More than one ID for a queue is a contradiction in
                # the journal: all are kept and read, and no verdict is attributed to the submission.
                result["journal"] = ids
                result["recovered_by_id"] = {}
                for deploy in ids:
                    try:
                        result["recovered_by_id"][deploy] = image(directory, checkout, ["read", deploy])["views"]
                    except Exception as error:
                        result["recovered_by_id"][deploy] = {"recovery_failed": f"{type(error).__name__}: {str(error)[:600]}"}
                if len(ids) == 1:
                    result["deploy"] = next(iter(ids))
                    result["recovered"] = result["recovered_by_id"][result["deploy"]]
                trace.write(json.dumps(dict(result, role=request["role"], batch=number, recovery=True)) + "\n")
                trace.flush()
            for deploy in {result.get("deploy"), *ids} - {None}:
                if deploy not in sent:
                    sent.append(deploy)
            try:
                views = result.get("views") or result.get("recovered") or {}
                states = {reader: view.get("state") for reader, view in views.items()}
                kinds = [r.get("kind") for r in views.get("observer", {}).get("receipts", [])]
                complete = set(states) == set(READERS) and set(states.values()) == {"DEPLOY_STATE_FINALIZED"}
                summary = f"{kinds} {'all four finalized' if complete else states}"
                if request["queue"] in conflicts:
                    summary = f"JOURNAL NAMES {len(conflicts[request['queue']])} IDS FOR THIS QUEUE; no verdict attributed"
            except Exception as error:  # a malformed reply is shown as such; the adapter decides about it
                summary = f"REPLY NOT UNDERSTOOD: {type(error).__name__}: {error}"
            print(f"{request['role']:7} q{request['queue']} {str(result.get('deploy'))[:16]} {summary}"
                  f"{' FAILED: ' + result['failed'][:120] if 'failed' in result else ''}", flush=True)
        if conflicts:
            reread = sorted(queue for request, result in zip(batch, results)
                            if "recovered_by_id" in result for queue in [request["queue"]] if queue in conflicts)
            raise RuntimeError(f"batch {number}: the journal names more than one ID for queue(s) {sorted(conflicts)}; "
                               f"all IDs are retained; read again only for the failed queue(s) {reread}; "
                               "see trace.jsonl")
        # A reply that succeeded must name the one ID the journal holds for its queue.
        mismatched = [request["queue"] for request, result in zip(batch, results)
                      if "failed" not in result and list(known.get(request["queue"], {})) != [result.get("deploy")]]
        if mismatched:
            raise RuntimeError(f"batch {number}: the reply for queue(s) {mismatched} names an ID that is not "
                               "the journal's ID for that queue; see trace.jsonl and sent.jsonl")
        if damaged:
            raise RuntimeError(f"batch {number}: {len(damaged)} journal lines could not be read; see trace.jsonl")
        failed = [result for result in results if "failed" in result]
        if failed:  # the batch is refused; every submission of it is already in the trace
            raise RuntimeError(f"batch {number}: {len(failed)} of {len(batch)} submissions failed; "
                               "see trace.jsonl for each, with the outcome read again where an ID was known")
        return results

    outcome = {"scenario": arguments.scenario, "started": since}
    try:
        outcome["result"] = activation_race.exercise(uuid.uuid4().hex, keys, arguments.scenario, submit)
    except Exception as error:  # the adapter's refusal is the result; the trace is kept either way
        outcome["refused"] = f"{type(error).__name__}: {error}"
    # Every deploy's events are kept, also when none is a rejection, with the logs that could not be read.
    outcome["lifecycle"] = {deploy: lifecycle(deploy, since) for deploy in sent}
    contended = [d for d, seen in outcome["lifecycle"].items()
                 if any("merge_rejected" in event or "retry" in event for event in seen["events"])]
    unread = [d for d, seen in outcome["lifecycle"].items() if seen["unread"]]
    (directory / "result.json").write_text(json.dumps(outcome, indent=1))
    print(json.dumps({k: v for k, v in outcome.items() if k != "lifecycle"}))
    print(f"deploys: {len(sent)}; with a merge rejection or a retry: {len(contended)}; "
          f"with a validator log that could not be read: {len(unread)}")
    return 0 if "result" in outcome else 1


if __name__ == "__main__":
    raise SystemExit(main())
