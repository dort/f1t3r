"""Two competing Start commands for one staged controller, sent through two validators at the same moment.

Asked for by Codex in rholang/STAGED.md. Nothing is dispatched: no provider and
no helper takes part. The script installs a staged controller on the separate
test shard, sends Hear and Ask one after the other, then sends two Start
commands with different references, one to test queue 1 and one to test queue
2, at the same wall-clock second. Each side reports what the node says about
its own deploy. Afterwards one more command that matches no rule reads the
controller's state, which names the reference that was kept.

Usage, from the repository root, with the test shard healthy:
    python3 -B failure_tests/race_starts.py [--if-checkout ../if] [--rounds 3]

It prints one JSON object per round. It decides nothing by itself; the reader
compares the two sides with the final state. For each side it also collects, from
the three test validators' logs, the node's own account of the deploy (events of
the log target f1r3fly.casper.deploy_lifecycle): where it was first carried,
whether it was rejected at a merge, and whether it was retried.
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
from rholang.staged import Command  # noqa: E402
from rholang.transport import TestShard  # noqa: E402


def side(checkout, run, queue, ref, send_at):
    mounts = [(ROOT / "rholang", "/probe/rholang"), (checkout / "chain_llm", "/if/chain_llm"),
              (ROOT / "failure_tests", "/tests"), (ROOT / "test_shard/upstream/docker", "/upstream")]
    command = ["docker", "run", "--rm", "-i", "--pull=never", "--network", "host", "--cap-drop=ALL",
               "-u", f"{os.getuid()}:{os.getgid()}", "-e", "HOME=/tmp"]
    for directory, target in mounts:
        command += ["-v", f"{directory}:{target}:ro"]
    command += ["-w", "/probe", "--entrypoint", "python", "if-iter", "-B", "/tests/race_in_image.py"]
    done = subprocess.run(command, input=json.dumps({"run": run, "queue": queue, "ref": ref, "send_at": send_at}),
                          text=True, capture_output=True, timeout=500)
    if done.returncode != 0:
        return {"queue": queue, "ref": ref, "error": done.stderr[-600:]}
    return json.loads(done.stdout)


def lifecycle(deploy_id, since):
    """The validators' lifecycle events for one deploy, in time order, without repeats of one event by one validator."""
    events = []
    for number in (1, 2, 3):
        logs = subprocess.run(["docker", "logs", "--since", since, f"test.validator{number}"],
                              capture_output=True, text=True, errors="replace")
        for line in (logs.stdout + logs.stderr).splitlines():
            if deploy_id not in line or "deploy_lifecycle" not in line:
                continue
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            events.append((entry.get("timestamp", "")[11:23], number, entry.get("event"),
                           entry.get("block_number") or entry.get("next_block"), entry.get("retry")))
    return [f"{time_} v{number} {event} {height if height else ''}{' retry' if retry else ''}".strip()
            for time_, number, event, height, retry in sorted(events)]


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--if-checkout", type=Path, default=ROOT.parent / "if")
    parser.add_argument("--rounds", type=int, default=3)
    arguments = parser.parse_args()
    checkout = arguments.if_checkout.resolve()
    shard = TestShard(checkout)
    for _ in range(arguments.rounds):
        run = uuid.uuid4().hex
        serial = [shard.submit(run, None, False, 3, staged=True),
                  shard.submit(run, Command("Hear", "input", "ping." + run), False, 1, staged=True),
                  shard.submit(run, Command("Ask", "model"), False, 2, staged=True)]
        since = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        send_at = time.time() + 20  # both containers are up and have signed well before this
        with ThreadPoolExecutor(2) as pool:
            sides = list(pool.map(lambda pair: side(checkout, run, pair[0], pair[1], send_at),
                                  [(1, "race-A"), (2, "race-B")]))
        after = shard.submit(run, Command("Inspect", "model"), False, 1, staged=True)
        for one in sides:
            if "deploy" in one:
                one["lifecycle"] = lifecycle(one["deploy"], since)
        print(json.dumps({"run": run, "before": [r["receipt"]["kind"] for r in serial], "sides": sides,
                          "state_after": {k: after["receipt"][k] for k in ("kind", "phase", "request")}}), flush=True)


if __name__ == "__main__":
    main()
