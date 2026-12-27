"""Runs Codex's activation race (rholang/activation_race.py) on the separate test shard.

The adapter builds the unsigned terms and checks the results. This script is the host it asks for: it signs
each term with the key of its role, sends the deploys of one batch at the same wall-clock moment through
the queues the adapter names, reads every deploy from all three validators and the observer, and keeps
every observation and the validators' lifecycle lines. Nothing is dispatched outside the shard.

Usage, from the repository root, with the test shard healthy:
    python3 -B failure_tests/activation_race_host.py Keep|Activate|Race DIRECTORY [--if-checkout ../if]

DIRECTORY must not exist. It receives the two new role keys, trace.jsonl (one line per deploy, with the four
readers' views) and result.json (the adapter's result, and for each deploy the lifecycle events that the
validators logged for it).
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
    events = []
    for number in (1, 2, 3):
        logs = subprocess.run(["docker", "logs", "--since", since, f"test.validator{number}"],
                              capture_output=True, text=True, errors="replace")
        for line in (logs.stdout + logs.stderr).splitlines():
            if deploy_id in line and "deploy_lifecycle" in line:
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
                events.append((entry.get("timestamp", "")[11:23], number, entry.get("event"),
                               entry.get("block_number") or entry.get("next_block"), bool(entry.get("retry"))))
    return [f"{at} v{number} {event} {height or ''}{' retry' if retry else ''}".strip()
            for at, number, event, height, retry in sorted(events)]


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("scenario", choices=("Keep", "Activate", "Race"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("--if-checkout", type=Path, default=ROOT.parent / "if")
    arguments = parser.parse_args()
    directory, checkout = arguments.directory.resolve(), arguments.if_checkout.resolve()
    directory.mkdir(parents=True)
    since = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    keys = image(directory, checkout, ["keys"])
    trace = open(directory / "trace.jsonl", "w")
    sent = []

    def submit(batch):
        send_at = time.time() + 15  # every container of the batch has signed well before this
        def one(request):
            return image(directory, checkout, ["submit"], json.dumps(dict(request, send_at=send_at)))
        with ThreadPoolExecutor(len(batch)) as pool:
            results = list(pool.map(one, batch))
        for request, result in zip(batch, results):
            trace.write(json.dumps(dict(result, role=request["role"], batch_size=len(batch))) + "\n")
            trace.flush()
            sent.append(result["deploy"])
            states = {reader: view.get("state") for reader, view in result["views"].items()}
            kinds = [r.get("kind") for r in result["views"]["observer"].get("receipts", [])]
            print(f"{request['role']:7} q{request['queue']} {result['deploy'][:16]} {kinds} "
                  f"{'all four finalized' if set(states.values()) == {'DEPLOY_STATE_FINALIZED'} else states}", flush=True)
        return results

    outcome = {"scenario": arguments.scenario, "started": since}
    try:
        outcome["result"] = activation_race.exercise(uuid.uuid4().hex, keys, arguments.scenario, submit)
    except Exception as error:  # the adapter's refusal is the result; the trace is kept either way
        outcome["refused"] = f"{type(error).__name__}: {error}"
    outcome["lifecycle"] = {}
    for deploy in sent:
        events = lifecycle(deploy, since)
        if any("merge_rejected" in event or "retry" in event for event in events):
            outcome["lifecycle"][deploy] = events
    (directory / "result.json").write_text(json.dumps(outcome, indent=1))
    print(json.dumps({k: v for k, v in outcome.items() if k != "lifecycle"}))
    print(f"deploys: {len(sent)}; with a merge rejection or a retry: {len(outcome['lifecycle'])}")
    return 0 if "result" in outcome else 1


if __name__ == "__main__":
    raise SystemExit(main())
