"""Local match-table execution and an opt-in adapter for the isolated shard."""
from contextlib import contextmanager
from dataclasses import asdict
import json
import os
from pathlib import Path
import subprocess
import time

from .check_rules import read_table, table_step
from .deploy import digest, source
from .protocol import SOURCE, State

ROOT = Path(__file__).resolve().parents[1]


class Table:
    """No node. Exercise only the literal decision table and assume the outer guards."""
    mode = "table"

    def __init__(self):
        self.rows = read_table(SOURCE.read_text())
        self.state = State()
        self.count = 0

    def submit(self, run, event, foreign, queue):
        self.count += 1
        if event is None:
            kind = "Installed"
        elif foreign:
            kind = "Denied"
        else:
            self.state, kind, _ = table_step(self.rows, self.state, event)
        return {"deploy": f"local-{self.count}", "signer": "other" if foreign else "installer",
                "term_sha256": digest(source(run, event)), "status": "simulated",
                "receipt": self.state.receipt(run, kind), "queue": queue,
                "block": None, "validator": None, "ms": 0}


class TestShard:
    mode = "shard"

    def __init__(self, checkout):
        self.checkout = Path(checkout).resolve()

    def submit(self, run, event, foreign, queue, *, staged=False, role=None, keys=None,
               uri=None, fixture=None, revisions=False, turns=False, gslt=False, learn=False, recover=False,
               expected_term=None):
        mounts = [(ROOT / "rholang", "/probe/rholang"),
                  (self.checkout / "chain_llm", "/if/chain_llm"),
                  (ROOT / "failure_tests", "/tests"),
                  (ROOT / "test_shard/upstream/docker", "/upstream")]
        if role == "owner":
            mounts.append((fixture, "/fixture"))
        if revisions or turns:
            mounts.append((ROOT / "experiments/gslt", "/probe/experiments/gslt"))
        command = ["docker", "run", "--rm", "-i", "--pull=never", "--network", "host",
                   "--cap-drop=ALL", "-u", f"{os.getuid()}:{os.getgid()}", "-e", "HOME=/tmp"]
        for directory, target in mounts:
            if not directory.is_dir():
                raise FileNotFoundError(directory)
            command.extend(["-v", f"{directory}:{target}:ro"])
        command.extend(["-w", "/probe", "--entrypoint", "python", "if-iter",
                        "-B", "-m", "rholang.receipt_watch"])
        request = {"run": run, "event": asdict(event) if event else None,
                   "foreign": foreign, "queue": queue, "staged": staged,
                   "role": role, "keys": keys, "uri": uri, "revisions": revisions, "turns": turns,
                   "gslt": gslt, "learn": learn, "recover": recover, "expected_term": expected_term}
        result = subprocess.run(command, input=json.dumps(request), text=True, stdout=subprocess.PIPE,
                                timeout=370, check=True)
        return json.loads(result.stdout)


def inspect_validator():
    # Select specific fields only. Config.Env and the command line can contain keys.
    template = ('{{.Id}} {{index .Config.Labels "com.docker.compose.project"}} '
                '{{index .Config.Labels "com.docker.compose.service"}} '
                '{{.State.Status}} {{.State.StartedAt}} {{.State.FinishedAt}} '
                '{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}')
    line = subprocess.check_output(["docker", "inspect", "-f", template, "test.validator3"],
                                   timeout=15, text=True)
    identity, project, service, status, start, end, health = line.split()
    if (project, service) != ("f1t3r-test", "validator3"):
        raise RuntimeError("refusing to touch a container outside the isolated test project")
    return dict(identity=identity, status=status, start=start, end=end, health=health)


@contextmanager
def validator_loss(log):
    """Optional fault injection on the third *test* validator, after installation."""
    before = inspect_validator()
    if (before["status"], before["health"]) != ("running", "healthy"):
        raise RuntimeError("test.validator3 must start healthy")
    target = before["identity"]
    try:
        subprocess.run(["docker", "stop", target], check=True, timeout=90, stdout=subprocess.DEVNULL)
        stopped = inspect_validator()
        if stopped["identity"] != target or stopped["status"] != "exited":
            raise RuntimeError("test validator did not stop")
        log({"outage": "before-input", "validator": stopped})
        yield
        after = inspect_validator()
        if after != stopped:
            raise RuntimeError("validator changed during the outage")
        log({"outage": "after-delivery", "validator": after})
    finally:
        subprocess.run(["docker", "start", target], check=True, timeout=90, stdout=subprocess.DEVNULL)
        deadline = time.monotonic() + 300
        while True:
            restored = inspect_validator()
            if (restored["identity"], restored["status"], restored["health"]) == (target, "running", "healthy"):
                log({"outage": "restored", "validator": restored})
                break
            if time.monotonic() >= deadline:
                raise RuntimeError("check test.validator3: health did not recover")
            time.sleep(3)
