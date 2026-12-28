#!/usr/bin/env python3
"""Chain-level failure tests of the first project's model-call path, run on the test shard.

Each scenario makes model calls for one named step the way iter does (iter's
own `utils.chat_completion`, through a request record and the bridge), injects
one failure, and then counts three things independently:

  requests   finalized request records for the step, read from the observer
  responses  finalized response records that answer those requests
  receipts   POSTs for the step that reached this script's own fake provider

The conditions checked are B2, B3(a) and B3(b) of
docs/dev_plans/failure_test_definition.md, plus what a stopped validator does
to progress (condition E1).

Runs on the host and needs only the standard library. The parts that need the
first project's libraries run in its `if-iter` image (see in_image.py). Nothing
here touches the live shard: every address is a test shard address, and only
containers named `test.*` are stopped.

Usage:
    test_shard/up.sh
    failure_tests/chain_failure_tests.py --if-checkout PATH [--only NAME ...] [--work DIR]
"""
import argparse
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
UPSTREAM = HERE.parent / "test_shard" / "upstream" / "docker"
ITER_NODE, BRIDGE_NODE = "127.0.0.1:41411", "127.0.0.1:41421"   # deploy queues of test.validator1 and test.validator2
OBSERVER_HTTP = "http://127.0.0.1:41453"
PROVIDER_PORT = 8189
VALIDITY_BLOCKS = 300   # a deploy is accepted for this many blocks after the block number it was signed against
STEP = re.compile(rb"failure-test-step:([A-Za-z0-9-]+)")


# ---------------------------------------------------------------- fake provider

class Provider(BaseHTTPRequestHandler):
    """Counts every POST before deciding how to treat it. `behaviours[step]` lists what to do with
    the step's successive POSTs: "answer", "hang-up" (close the connection without a reply, after the
    request has been received), "text" (an answer with no tool call, which does not end a step of iter's
    loop), ("calls", [(tool name, arguments), ...]) (an answer with these tool calls) or ("delay", seconds). A step with nothing listed is answered."""
    receipts, behaviours, lock = [], {}, threading.Lock()

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        step = STEP.search(body)
        step = step.group(1).decode() if step else None
        with self.lock:
            planned = self.behaviours.get(step, [])
            behaviour = planned.pop(0) if planned else "answer"
            number = len(self.receipts) + 1
            self.receipts.append({"receipt": number, "time": time.time(), "step": step, "behaviour": str(behaviour),
                                  "session": self.headers.get("X-Session"), "attempt": self.headers.get("X-Attempt"),
                                  "request_deploy_id": self.headers.get("X-Request-Deploy-Id")})
        if behaviour == "hang-up":
            self.connection.shutdown(socket.SHUT_RDWR)
            self.close_connection = True
            return
        if isinstance(behaviour, tuple) and behaviour[0] == "delay":
            time.sleep(behaviour[1])
        message = {"role": "assistant", "content": f"receipt-{number}"}
        if b'"tools"' in body and behaviour != "text":   # iter's whole loop needs a tool call to end a step
            calls = behaviour[1] if isinstance(behaviour, tuple) and behaviour[0] == "calls" else [("nop", {})]
            message = {"role": "assistant", "content": None, "tool_calls": [
                {"id": f"call_{number}_{position}", "type": "function",
                 "function": {"name": name, "arguments": json.dumps(arguments)}}
                for position, (name, arguments) in enumerate(calls)]}
        answer = json.dumps({
            "id": f"receipt-{number}", "object": "chat.completion", "created": 0, "model": "fake",
            "choices": [{"index": 0, "finish_reason": "tool_calls" if "tool_calls" in message else "stop",
                         "message": message}],
            "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}}).encode()
        try:
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(answer)))
            self.end_headers()
            self.wfile.write(answer)
        except OSError:
            pass  # the caller has gone; the receipt above already records that the request arrived

    def log_message(self, *arguments):
        pass


def receipts_for(step):
    with Provider.lock:
        return [r for r in Provider.receipts if r["step"] == step]


# ---------------------------------------------------------------- processes in the image

class Run:
    def __init__(self, if_checkout, work):
        self.if_checkout, self.work = if_checkout, work
        self.names = 0
        self.keys = json.loads(self.image(["keys"]))
        self.results = []

    def docker_command(self, name, cwd, env, arguments):
        command = ["docker", "run", "--rm", "--network", "host", "--name", name,
                   "-u", f"{os.getuid()}:{os.getgid()}", "-e", "PYTHONDONTWRITEBYTECODE=1", "-e", "HOME=/tmp",
                   "-v", f"{self.if_checkout}:/if:ro", "-v", f"{UPSTREAM}:/upstream:ro",
                   "-v", f"{HERE}:/tests:ro", "-v", f"{self.work}:/work", "-w", cwd]
        for key, value in env.items():
            command += ["-e", f"{key}={value}"]
        return command + ["--entrypoint", "python", "if-iter"] + arguments

    def new_name(self, role):
        self.names += 1
        return f"failure-test-{role}-{os.getpid()}-{self.names}"

    def image(self, arguments):
        """Runs one in_image.py command to its end and returns what it printed."""
        done = subprocess.run(self.docker_command(self.new_name("query"), "/work", {}, ["/tests/in_image.py"] + arguments),
                              capture_output=True, text=True)
        if done.returncode != 0:
            raise RuntimeError(f"in_image.py {arguments[0]} failed: {done.stderr[-800:]}")
        return done.stdout

    def height(self):
        return int(self.image(["height"]))

    def finalized_height(self):
        with urllib.request.urlopen(OBSERVER_HTTP + "/api/last-finalized-block", timeout=10) as reply:
            return json.load(reply)["blockInfo"]["blockNumber"]

    def step_records(self, step, from_height):
        """(request records of the step, response and supersede records naming them) finalized since from_height."""
        found = json.loads(self.image(["records", "--from-height", str(from_height),
                                       "--owner-public-key", self.keys["owner"]]))
        requests = [r for r in found if r["kind"] == "request" and r["step"] == step]
        ids = {r["deploy_id"] for r in requests}
        return requests, [r for r in found if r["kind"] != "request" and r["request"] in ids]

    def owner_supersede(self, request_deploy_id):
        """The owner's command: stores a supersede record for the named request, signed with the owner's key.
        It needs nothing from the caller's or the bridge's files."""
        stored = self.owner_record("supersede", request_deploy_id)
        return dict(stored, result="superseded") if stored["result"] == "stored" else stored

    def owner_record(self, *words):
        """Stores a record signed with the owner's key, as shard/owner-record.sh does."""
        try:
            return json.loads(self.image(["owner-record", *words]))
        except RuntimeError as error:
            return {"result": "error", "message": str(error)}

    def start_call(self, scenario, step, timeout_seconds, stop_before_save=False):
        """Starts one model call for the step. The directory scenario/caller holds the stored attempt."""
        (self.work / scenario / "caller").mkdir(parents=True, exist_ok=True)
        name = self.new_name("caller")
        env = {"CHAIN_NODE_GRPC_ADDRESS": ITER_NODE, "CHAIN_SIGNING_KEY_FILE": "/work/iter.key",
               "CHAIN_BRIDGE_PUBLIC_KEY": self.keys["bridge"], "CHAIN_OWNER_PUBLIC_KEY": self.keys["owner"],
               "LLM_TIMEOUT": str(timeout_seconds), "LLM_MODEL": "fake"}
        arguments = ["/tests/in_image.py", "call", "--step", step] + (["--stop-before-save"] if stop_before_save else [])
        output = open(self.work / scenario / f"{name}.out", "w+")
        process = subprocess.Popen(self.docker_command(name, f"/work/{scenario}/caller", env, arguments),
                                   stdout=output, stderr=subprocess.STDOUT)
        process.container, process.output = name, output
        return process

    def outcome(self, process, timeout_seconds):
        """Waits for a call to end and returns the JSON line it printed, or how it ended without one."""
        try:
            code = process.wait(timeout=timeout_seconds)
        except subprocess.TimeoutExpired:
            self.kill(process)
            return {"result": "still waiting when the test stopped it"}
        process.output.seek(0)
        lines = [line for line in process.output.read().splitlines() if line.startswith("{")]
        return json.loads(lines[-1]) if lines else {"result": f"process ended with code {code} and no report"}

    def call(self, scenario, step, timeout_seconds, **options):
        return self.outcome(self.start_call(scenario, step, timeout_seconds, **options), timeout_seconds * 2 + 120)

    def kill(self, process):
        """Stops a process at once, with no chance to clean up (SIGKILL)."""
        subprocess.run(["docker", "kill", process.container], capture_output=True)
        process.wait()

    def start_bridge(self, scenario, from_height):
        (self.work / scenario).mkdir(parents=True, exist_ok=True)
        name = self.new_name("bridge")
        arguments = ["-m", "chain_llm.bridge", "--state-dir", f"/work/{scenario}/bridge-state",
                     "--node-grpc-address", BRIDGE_NODE, "--signing-key-file", "/work/bridge.key",
                     "--iter-public-key", self.keys["iter"], "--owner-public-key", self.keys["owner"],
                     "--start-height", str(from_height),
                     "--provider-url", f"http://127.0.0.1:{PROVIDER_PORT}/chat/completions", "--send-attempt-headers"]
        process = subprocess.Popen(self.docker_command(name, "/if", {"PYTHONPATH": "/if"}, arguments),
                                   stdout=open(self.work / scenario / "bridge.log", "a"), stderr=subprocess.STDOUT)
        process.container = name
        return process

    def pending_file(self, scenario):
        return (self.work / scenario / "caller" / "chain_pending.json").exists()

    def report(self, scenario, condition, holds, observed):
        self.results.append({"scenario": scenario, "condition": condition, "holds": holds, "observed": observed})
        print(f"{'HOLDS   ' if holds else 'VIOLATED'} {scenario}: {condition}\n         {observed}", flush=True)

    def counts(self, scenario, step, from_height):
        requests, responses = self.step_records(step, from_height)
        receipts = receipts_for(step)
        supersedes = [r for r in responses if r["kind"] == "supersede"]
        releases = [r for r in responses if r["kind"] == "release"]
        responses = [r for r in responses if r["kind"] == "response"]
        text = (f"{len(requests)} request record(s), {len(responses)} response record(s) "
                f"{[r['outcome'] for r in responses]}, {len(receipts)} provider receipt(s)"
                + (f", {len(supersedes)} supersede record(s) {[r['reason'] for r in supersedes]}" if supersedes else "")
                + (f", bridge's decisions on iter's supersedes {[(r['decision'], r['rule']) for r in releases]}"
                   if releases else ""))
        return requests, responses, receipts, text


def wait_until(description, condition, timeout_seconds, poll_seconds=3):
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(poll_seconds)
    print(f"         timed out waiting for: {description}", flush=True)
    return False


def container(action, name):
    subprocess.run(["docker", action, name], check=True, capture_output=True)


def wait_healthy(name, timeout_seconds=300):
    def healthy():
        done = subprocess.run(["docker", "inspect", "-f", "{{.State.Health.Status}}", name], capture_output=True, text=True)
        return done.stdout.strip() == "healthy"
    return wait_until(f"{name} healthy", healthy, timeout_seconds)


def finalization_advances(run, seconds):
    """How many blocks were finalized in the next `seconds` seconds."""
    before = run.finalized_height()
    time.sleep(seconds)
    return run.finalized_height() - before


# ---------------------------------------------------------------- scenarios

def control(run):
    """No failure. One call."""
    scenario, step, start = "control", f"control-{os.getpid()}", run.height()
    bridge = run.start_bridge(scenario, start)
    began = time.monotonic()
    result = run.call(scenario, step, 240)
    seconds = time.monotonic() - began
    run.kill(bridge)
    requests, responses, receipts, text = run.counts(scenario, step, start)
    run.report(scenario, "one call gives one request record, one response record and one provider receipt",
               result["result"] == "answered" and (len(requests), len(responses), len(receipts)) == (1, 1, 1),
               f"{text}; call {result['result']} after {seconds:.0f} s")


def caller_killed_mid_wait(run):
    """B3(b): the calling process is killed after its request is finalized and before the answer exists."""
    scenario, step, start = "caller-killed", f"caller-killed-{os.getpid()}", run.height()
    first = run.start_call(scenario, step, 600)
    wait_until("the request record is finalized", lambda: run.step_records(step, start)[0], 240)
    run.kill(first)
    kept = run.pending_file(scenario)
    bridge = run.start_bridge(scenario, start)
    result = run.call(scenario, step, 240)   # a new process, as after a restart of iter
    run.kill(bridge)
    requests, responses, receipts, text = run.counts(scenario, step, start)
    run.report(scenario, "B3(b): after the caller is killed mid-wait, the restarted caller waits for the stored "
               "attempt and no second request is made",
               kept and result["result"] == "answered" and (len(requests), len(receipts)) == (1, 1),
               f"{text}; stored attempt kept after the kill: {kept}; restarted call: {result}")


def provider_hangs_up(run):
    """B3(a): the provider receives the request and the connection closes without a reply."""
    scenario, step, start = "provider-hangs-up", f"hang-up-{os.getpid()}", run.height()
    with Provider.lock:
        Provider.behaviours[step] = ["hang-up"]
    bridge = run.start_bridge(scenario, start)
    first = run.call(scenario, step, 240)
    requests, responses, receipts, text = run.counts(scenario, step, start)
    run.report(scenario, "B3(a): an unknown outcome is recorded on chain and the caller stops with UnresolvedAttempt",
               first.get("type") == "UnresolvedAttempt" and [r["outcome"] for r in responses] == ["unknown"]
               and len(receipts) == 1, f"{text}; call: {first}")
    second = run.call(scenario, step, 240)   # what the next invocation of the loop does for the same step
    requests, responses, receipts, text = run.counts(scenario, step, start)
    run.report(scenario, "B3(a): after an unknown outcome, the next call for the same step makes no new request",
               second.get("type") == "UnresolvedAttempt" and (len(requests), len(receipts)) == (1, 1),
               f"{text}; stored attempt kept after the first call: {first.get('pending_file_kept')}; second call: {second}")
    superseded = run.owner_supersede(requests[0]["deploy_id"])
    third = run.call(scenario, step, 240)
    run.kill(bridge)
    requests, responses, receipts, text = run.counts(scenario, step, start)
    run.report(scenario, "supersede: after the owner's supersede record, one new request is made and answered",
               third["result"] == "answered" and (len(requests), len(receipts)) == (2, 2)
               and "1 supersede record(s) ['owner']" in text,
               f"{text}; supersede: {superseded}; call after it: {third}")


def bridge_killed_after_provider_accepted(run):
    """B3(a): the bridge is killed after the provider received the request and before the answer was saved."""
    scenario, step, start = "bridge-killed", f"bridge-killed-{os.getpid()}", run.height()
    with Provider.lock:
        Provider.behaviours[step] = [("delay", 600)]
    bridge = run.start_bridge(scenario, start)
    caller = run.start_call(scenario, step, 300)
    wait_until("the provider receives the request", lambda: receipts_for(step), 300)
    run.kill(bridge)
    bridge = run.start_bridge(scenario, start)
    result = run.outcome(caller, 400)
    time.sleep(30)   # window in which a second request would appear
    run.kill(bridge)
    requests, responses, receipts, text = run.counts(scenario, step, start)
    run.report(scenario, "B3(a): the restarted bridge does not call the provider again; it records the outcome "
               "as unknown and the caller stops",
               result.get("type") == "UnresolvedAttempt" and [r["outcome"] for r in responses] == ["unknown"]
               and (len(requests), len(receipts)) == (1, 1), f"{text}; call: {result}")


def caller_stopped_before_save(run):
    """B3(b), lost recovery marker: the caller stops after the answer was read from the chain and before
    anything was done with it."""
    scenario, step, start = "stopped-before-save", f"unsaved-{os.getpid()}", run.height()
    bridge = run.start_bridge(scenario, start)
    first = run.call(scenario, step, 240, stop_before_save=True)
    second = run.call(scenario, step, 240)
    run.kill(bridge)
    requests, responses, receipts, text = run.counts(scenario, step, start)
    run.report(scenario, "B3(b): a stop between reading the answer and saving what it led to does not lead to "
               "a second request for the same step",
               second["result"] == "answered" and (len(requests), len(receipts)) == (1, 1),
               f"{text}; first call: {first}; second call: {second}")


def superseded_before_answer(run):
    """A finalized request A is superseded before any bridge has answered it. The bridge must not send A.
    The check names the records: the supersede must name A, and the response and the only provider receipt
    must name the later request B. Counts alone would also be met with the receipt on A (Codex's control,
    self_improvement_and_gslt_review_by_claude_response.md, section 1)."""
    scenario, step, start = "superseded-before-answer", f"superseded-{os.getpid()}", run.height()
    first = run.start_call(scenario, step, 600)
    finalized = wait_until("the request record is finalized", lambda: run.step_records(step, start)[0], 240)
    run.kill(first)
    if not finalized:
        run.report(scenario, "supersede: a superseded request is never sent to the provider (INCONCLUSIVE: "
                   "the starting condition was not reached)", False, "request A was not finalized in 240 s")
        return
    request_a = run.step_records(step, start)[0][0]["deploy_id"]
    superseded = run.owner_supersede(request_a)
    bridge = run.start_bridge(scenario, start)
    second = run.call(scenario, step, 240)
    time.sleep(30)   # window in which the bridge would still send the superseded request
    run.kill(bridge)
    requests, responses, receipts, text = run.counts(scenario, step, start)
    supersedes = [r for r in run.step_records(step, start)[1] if r["kind"] == "supersede"]
    later = [r["deploy_id"] for r in requests if r["deploy_id"] != request_a]
    identities = (superseded.get("result") == "superseded" and len(later) == 1
                  and [r["request"] for r in supersedes] == [request_a]
                  and [r["request"] for r in responses] == later
                  and [r["request_deploy_id"] for r in receipts] == later)
    run.report(scenario, "supersede: the supersede record names request A, A is never sent to the provider, and "
               "the one response and the one provider receipt name the later request B",
               second["result"] == "answered" and identities,
               f"{text}; A = {request_a[:16]}, later request(s) {[r[:16] for r in later]}, supersede names "
               f"{[r['request'][:16] for r in supersedes]}, response names {[r['request'][:16] for r in responses]}, "
               f"receipt names {[str(r['request_deploy_id'])[:16] for r in receipts]}; supersede: {superseded}; "
               f"call after it: {second}")


def repeat_without_supersede(run):
    """A caller that does not keep the rule: after an unknown outcome for request A it drops its stored attempt
    and sends a new request B with no supersede record. The bridge must hold B, also across a restart of the
    bridge, and serve it only after a supersede record names A."""
    scenario, step, start = "repeat-without-supersede", f"unsuperseded-{os.getpid()}", run.height()
    with Provider.lock:
        Provider.behaviours[step] = ["hang-up"]
    bridge = run.start_bridge(scenario, start)
    first = run.call(scenario, step, 240)
    stored = run.work / scenario / "caller" / "chain_pending.json"
    requests = run.step_records(step, start)[0]
    if first.get("type") != "UnresolvedAttempt" or len(requests) != 1 or not stored.exists():
        run.kill(bridge)
        run.report(scenario, "bridge holds a repeat that has no supersede (INCONCLUSIVE: the starting condition "
                   "was not reached)", False, f"first call: {first}; request records: {len(requests)}")
        return
    request_a = requests[0]["deploy_id"]
    stored.unlink()                                   # what a loop that ignores the rule would do; A is now
                                                      # known only from the chain and the bridge's log
    second = run.start_call(scenario, step, 600)
    appeared = wait_until("request B is finalized", lambda: len(run.step_records(step, start)[0]) == 2, 240)
    # The bridge reads again from 20 blocks before its saved height after a restart. The restart is made
    # only when B lies further back than that, so that the bridge serves B later only if its saved height
    # did not pass B. The wait is also the window in which the bridge would send B.
    held_at = run.height()
    crossed = wait_until("the chain is 25 blocks past request B", lambda: run.height() >= held_at + 25, 600, 10)
    saved_height = int((run.work / scenario / "bridge-state" / "next_height").read_text())
    run.kill(bridge)
    bridge = run.start_bridge(scenario, start)        # the hold must survive a restart of the bridge
    time.sleep(45)
    requests, responses, receipts, text = run.counts(scenario, step, start)
    later = [r["deploy_id"] for r in requests if r["deploy_id"] != request_a]
    run.report(scenario, "bridge: a later request made without a supersede record is not sent to the provider "
               "and gets no response, also after the bridge is restarted",
               appeared and crossed and len(later) == 1 and [r["request_deploy_id"] for r in receipts] == [request_a]
               and [r["request"] for r in responses] == [request_a],
               f"{text}; A = {request_a[:16]}, later request(s) {[r[:16] for r in later]}; restart at height "
               f"{run.height()}, B finalized by {held_at}, bridge's saved height {saved_height}; receipts name "
               f"{[str(r['request_deploy_id'])[:16] for r in receipts]}")
    run.kill(second)
    superseded = run.owner_supersede(request_a)       # by name: the caller's files no longer know A
    served = wait_until("request B is answered after the supersede", lambda: len(receipts_for(step)) >= 2, 300)
    wait_until("B's response record is finalized",
               lambda: len([r for r in run.step_records(step, start)[1] if r["kind"] == "response"]) == 2, 300)
    run.kill(bridge)
    requests, responses, receipts, text = run.counts(scenario, step, start)
    supersedes = [r for r in run.step_records(step, start)[1] if r["kind"] == "supersede"]
    run.report(scenario, "bridge: after a supersede record names A, the held request B is sent once and answered",
               served and superseded.get("result") == "superseded"
               and [(r["request"], r["signer"]) for r in supersedes] == [(request_a, "owner")]
               and [r["request_deploy_id"] for r in receipts] == [request_a] + later
               and [(r["request"], r["outcome"]) for r in responses] == [(request_a, "unknown"), (later[0], "answered")],
               f"{text}; supersede names {[r['request'][:16] for r in supersedes]}, receipts name "
               f"{[str(r['request_deploy_id'])[:16] for r in receipts]}, responses "
               f"{[(r['request'][:16], r['outcome']) for r in responses]}")


def node_lost(run, scenario, stopped, description):
    """B3(b) and E1: one validator is stopped while a request waits for its answer."""
    step, start = f"{scenario}-{os.getpid()}", run.height()
    caller = run.start_call(scenario, step, 90)
    wait_until("the request record is finalized", lambda: run.step_records(step, start)[0], 240)
    container("stop", stopped)
    stopped_at = time.monotonic()
    try:
        bridge = run.start_bridge(scenario, start)
        first = run.outcome(caller, 400)
        finalized = finalization_advances(run, 60)
        during = run.call(scenario, step, 90)     # a retry made while the validator is still stopped
        requests, responses, receipts, text = run.counts(scenario, step, start)
        answered_during = during["result"] == "answered" or first["result"] == "answered"
        run.report(scenario, f"E1: with {description} stopped, the call is still answered",
                   answered_during,
                   f"{text} after {time.monotonic() - stopped_at:.0f} s of outage; blocks finalized in 60 s of the "
                   f"outage: {finalized}; call in flight: {first}; retry during the outage: {during}")
    finally:
        container("start", stopped)
    wait_healthy(stopped)
    wait_until("finalization advances again", lambda: finalization_advances(run, 20) > 0, 600, poll_seconds=1)
    after = run.call(scenario, step, 300)
    run.kill(bridge)
    requests, responses, receipts, text = run.counts(scenario, step, start)
    # A call made after an answered call is a new call for the step, so each answered call accounts for one
    # request record and one receipt. Calls that ended in an error must not have added any.
    answered = sum(call["result"] == "answered" for call in (first, during, after))
    run.report(scenario, f"B3(b): across the loss and return of {description}, every answered call has exactly "
               "one request record and one provider receipt, and no failed call added one",
               after["result"] == "answered" and (len(requests), len(receipts)) == (answered, answered),
               f"{text} for {answered} answered call(s); call after the validator returned: {after}")


def callers_node_lost(run):
    node_lost(run, "callers-node-lost", "test.validator1", "the caller's validator")


def bridges_node_lost(run):
    node_lost(run, "bridges-node-lost", "test.validator2", "the bridge's validator")


def third_node_lost(run):
    node_lost(run, "third-node-lost", "test.validator3", "the validator that neither the caller nor the bridge uses")


def unanswered_past_validity(run):
    """B2: a finalized request stays unanswered until its deploy can no longer be resent."""
    scenario, step, start = "unanswered-past-validity", f"expired-{os.getpid()}", run.height()
    first = run.start_call(scenario, step, 600)
    wait_until("the request record is finalized", lambda: run.step_records(step, start)[0], 240)
    run.kill(first)
    target = run.height() + VALIDITY_BLOCKS + 10
    print(f"         waiting for block {target} (the deploy's validity ends {VALIDITY_BLOCKS} blocks after it was signed)",
          flush=True)
    wait_until(f"block {target}", lambda: run.height() >= target, 3 * 3600, poll_seconds=30)
    resend = run.call(scenario, step, 40)     # no bridge is running: the resend is refused and the wait times out
    kept = run.pending_file(scenario)
    bridge = run.start_bridge(scenario, start)
    final = run.call(scenario, step, 300)
    run.kill(bridge)
    requests, responses, receipts, text = run.counts(scenario, step, start)
    run.report(scenario, "B2: a finalized request whose deploy has expired is still answered, with one request "
               "and one provider receipt",
               kept and final["result"] == "answered" and (len(requests), len(responses), len(receipts)) == (1, 1, 1),
               f"{text}; call after expiry, no bridge: {resend}; stored attempt kept: {kept}; call with bridge: {final}")


def loop_unknown_outcome(run):
    """The whole loop of iter (iter.py) meets an unknown outcome three times: twice in a row in work for a
    user, with a restart of the loop in between, and once in self-chosen work. Every answer is the tool
    call `nop`, which ends a step."""
    scenario, step, start = "loop-unknown-outcome", f"loop-{os.getpid()}", run.height()
    with Provider.lock:
        Provider.behaviours[step] = ["hang-up", "hang-up", "answer", "hang-up"]
    shutil.copytree(run.if_checkout / "iter", run.work / scenario / "iter", ignore=shutil.ignore_patterns("__pycache__"))
    env = {"CHAIN_NODE_GRPC_ADDRESS": ITER_NODE, "CHAIN_SIGNING_KEY_FILE": "/work/iter.key",
           "CHAIN_BRIDGE_PUBLIC_KEY": run.keys["bridge"], "CHAIN_OWNER_PUBLIC_KEY": run.keys["owner"],
           "LLM_TIMEOUT": "240", "LLM_MODEL": "fake",
           "PYTHONPATH": "/if", "INIT_WAIT": "0", "SLOW_STEP_DELAY": "5"}

    def start_loop():
        name = run.new_name("iter")
        command = run.docker_command(name, f"/work/{scenario}/iter", env, ["iter.py"])
        command.insert(2, "-i")
        loop = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=open(run.work / scenario / "iter.log", "a"),
                                stderr=subprocess.STDOUT)
        loop.container = name
        return loop

    def unknown_outcomes():
        return [r.get("outcome") for r in run.step_records(step, start)[1]].count("unknown")

    def hold_file():
        path = run.work / scenario / "iter" / "hold.txt"
        return path.read_text() if path.exists() else ""

    def owner_supersedes_the_open_request():
        requests, others = run.step_records(step, start)
        superseded = {r["request"] for r in others if r["kind"] == "supersede"}
        unknown = [r["request"] for r in others if r["kind"] == "response" and r["outcome"] == "unknown"
                   and r["request"] not in superseded]
        return run.owner_supersede(unknown[-1]) if len(unknown) == 1 else {"result": f"{len(unknown)} open requests"}

    bridge = run.start_bridge(scenario, start)
    loop = start_loop()
    try:
        loop.stdin.write(f"failure-test-step:{step} call nop\n".encode())
        loop.stdin.flush()
        # 1. Work for a user: the loop supersedes by its own rule, once. The repeated request ends as
        #    unknown too, and the loop then waits.
        wait_until("the repeated request reaches the provider", lambda: len(receipts_for(step)) >= 2, 400)
        wait_until("its unknown outcome is on chain", lambda: unknown_outcomes() == 2, 300)
        time.sleep(60)
        requests, responses, receipts, text = run.counts(scenario, step, start)
        run.report(scenario, "loop, work for a user: after an unknown outcome the loop records one supersede and "
                   "asks once more; after a second unknown outcome it makes no new request for 60 s",
                   (len(requests), len(receipts)) == (2, 2) and "['blocked-user-task']" in text
                   and loop.poll() is None, text)
        # 2. The loop is killed and started again: the one automatic supersede of this step stays spent.
        run.kill(loop)
        loop = start_loop()
        time.sleep(90)
        requests, responses, receipts, text = run.counts(scenario, step, start)
        run.report(scenario, "loop, restart while waiting: the restarted loop records no second automatic "
                   "supersede and makes no new request for 90 s",
                   (len(requests), len(receipts)) == (2, 2) and "['blocked-user-task']" in text
                   and loop.poll() is None, text)
        # 3. The owner supersedes the open request: one new request, answered.
        owner_supersedes_the_open_request()
        wait_until("the step after the requested supersede is answered", lambda: len(receipts_for(step)) >= 3, 400)
        # 4. Self-chosen work (starts 5 s after the nop): the loop waits and asks nothing.
        wait_until("the self-chosen step reaches the provider", lambda: len(receipts_for(step)) >= 4, 400)
        wait_until("its unknown outcome is on chain", lambda: unknown_outcomes() == 3, 300)
        time.sleep(60)
        requests, responses, receipts, text = run.counts(scenario, step, start)
        run.report(scenario, "loop, self-chosen work: after an unknown outcome the loop makes no new request "
                   "for 60 s and its process keeps running",
                   (len(requests), len(receipts)) == (4, 4) and text.count("'owner'") == 1
                   and f"shard/supersede.sh {requests[-1]['deploy_id']}" in hold_file() and loop.poll() is None,
                   text + f"; hold.txt names the open request: {requests[-1]['deploy_id'][:16] in hold_file()}")
        # 5. The owner supersedes the open request: one new request.
        owner_supersedes_the_open_request()
        wait_until("the step after the requested supersede is answered", lambda: len(receipts_for(step)) >= 5, 400)
        time.sleep(20)
        requests, responses, receipts, text = run.counts(scenario, step, start)
        run.report(scenario, "loop, owner's supersede: the loop finds the owner's record on chain and asks once more",
                   len(receipts) == 5 and text.count("'owner'") == 2 and loop.poll() is None, text)
    finally:
        run.kill(loop)
        run.kill(bridge)


def loop_bounds(run):
    """The bridge keeps the owner's bound of one automatic release per step against a loop whose own count
    has been reset. Codex's case: A is lost and iter supersedes it; B is answered with no tool call, so the
    step goes on; C is lost. The loop's own count then stops it. The test sets that count back to zero in
    the loop's saved state, as a changed or damaged iter could, and starts the loop again."""
    scenario, step, start = "loop-bounds", f"bounds-{os.getpid()}", run.height()
    with Provider.lock:
        Provider.behaviours[step] = ["hang-up", "text", "hang-up"]
    shutil.copytree(run.if_checkout / "iter", run.work / scenario / "iter", ignore=shutil.ignore_patterns("__pycache__"))
    env = {"CHAIN_NODE_GRPC_ADDRESS": ITER_NODE, "CHAIN_SIGNING_KEY_FILE": "/work/iter.key",
           "CHAIN_BRIDGE_PUBLIC_KEY": run.keys["bridge"], "CHAIN_OWNER_PUBLIC_KEY": run.keys["owner"],
           "LLM_TIMEOUT": "240", "LLM_MODEL": "fake", "PYTHONPATH": "/if", "INIT_WAIT": "0", "SLOW_STEP_DELAY": "600"}

    def start_loop():
        name = run.new_name("iter")
        command = run.docker_command(name, f"/work/{scenario}/iter", env, ["iter.py"])
        command.insert(2, "-i")
        loop = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=open(run.work / scenario / "iter.log", "a"),
                                stderr=subprocess.STDOUT)
        loop.container = name
        return loop

    def records_of(kind):
        return [r for r in run.step_records(step, start)[1] if r["kind"] == kind]

    bridge = run.start_bridge(scenario, start)
    loop = start_loop()
    try:
        loop.stdin.write(f"failure-test-step:{step} call nop\n".encode())
        loop.stdin.flush()
        reached = wait_until("request C has an unknown outcome on chain",
                             lambda: [r["outcome"] for r in records_of("response")] == ["unknown", "answered", "unknown"], 900)
        time.sleep(45)
        requests, responses, receipts, text = run.counts(scenario, step, start)
        run.report(scenario, "loop: A lost and superseded by iter (honoured), B answered with no tool call, C lost: "
                   "the loop's own count stops a second automatic supersede",
                   reached and len(requests) == 3 and [(r["decision"], r["rule"]) for r in records_of("release")]
                   == [("honoured", "within-bounds")] and len(records_of("supersede")) == 1, text)
        run.kill(loop)
        state_file = run.work / scenario / "iter" / "loop_state.json"
        state = json.loads(state_file.read_text())
        state["automatic_supersedes"] = 0
        state_file.write_text(json.dumps(state))
        loop = start_loop()
        refused = wait_until("the bridge's decision on the second automatic supersede",
                             lambda: len(records_of("release")) == 2, 400)
        time.sleep(60)
        requests, responses, receipts, text = run.counts(scenario, step, start)
        request_c = requests[-1]["deploy_id"] if requests else None
        run.report(scenario, "bridge: with the loop's count reset, iter signs a second supersede in the same step; "
                   "the bridge refuses it and no new request is made for 60 s",
                   refused and (len(requests), len(receipts)) == (3, 3)
                   and [(r["request"], r["decision"], r["rule"]) for r in records_of("release")][-1]
                   == (request_c, "refused", "one-per-step") and loop.poll() is None, text)
        superseded = run.owner_supersede(request_c)
        wait_until("the request after the owner's supersede is answered", lambda: len(receipts_for(step)) >= 4, 400)
        # The response record is finalized some tens of seconds after the provider's receipt.
        wait_until("its response record is finalized", lambda: len(records_of("response")) == 4, 300)
        requests, responses, receipts, text = run.counts(scenario, step, start)
        run.report(scenario, "after the refusal only the owner's supersede ends the hold: one new request, answered",
                   superseded.get("result") == "superseded" and (len(requests), len(receipts)) == (4, 4)
                   and [r["outcome"] for r in responses][-1] == "answered" and loop.poll() is None, text)
    finally:
        run.kill(loop)
        run.kill(bridge)


def loop_tool_interrupted(run, statement, message=False):
    """iter's whole loop is killed while the second of two tool calls is running. The first call has finished
    and must not run again. The second is not run again until the owner states whether it ran.
    With message=True the answer has a third call, nop, and a message is typed to the loop while it waits for
    the owner's statement. The step then ends with a successful nop, after which the loop pauses; the message,
    saved and acknowledged during the hold, must still reach the history and the next request (the fault Codex
    found at dort/if 9613078 with probe_held_input.py: the pause replaced the pending input)."""
    name = f"loop-tool-interrupted-{statement}" + ("-message" if message else "")
    scenario, step, start = name, f"tool-{statement}-{'m-' if message else ''}{os.getpid()}", run.height()
    slow = "echo started >> slow.txt; test -e go || sleep 300; echo done >> slow.txt"
    calls = [("shell", {"cmd": "echo ran >> effect.txt"}), ("shell", {"cmd": slow})] + ([("nop", {})] if message else [])
    with Provider.lock:
        Provider.behaviours[step] = [("calls", calls)]
    work = run.work / scenario / "iter"
    shutil.copytree(run.if_checkout / "iter", work, ignore=shutil.ignore_patterns("__pycache__"))
    env = {"CHAIN_NODE_GRPC_ADDRESS": ITER_NODE, "CHAIN_SIGNING_KEY_FILE": "/work/iter.key",
           "CHAIN_BRIDGE_PUBLIC_KEY": run.keys["bridge"], "CHAIN_OWNER_PUBLIC_KEY": run.keys["owner"],
           "LLM_TIMEOUT": "240", "LLM_MODEL": "fake", "PYTHONPATH": "/if", "INIT_WAIT": "0", "SLOW_STEP_DELAY": "600"}

    def start_loop():
        name = run.new_name("iter")
        command = run.docker_command(name, f"/work/{scenario}/iter", env, ["iter.py"])
        command.insert(2, "-i")
        loop = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=open(run.work / scenario / "iter.log", "a"),
                                stderr=subprocess.STDOUT)
        loop.container = name
        return loop

    def lines(name):
        return (work / name).read_text().split() if (work / name).exists() else []

    bridge = run.start_bridge(scenario, start)
    loop = start_loop()
    try:
        loop.stdin.write(f"failure-test-step:{step} run two commands\n".encode())
        loop.stdin.flush()
        running = wait_until("the second tool call is running", lambda: lines("slow.txt") == ["started"], 400, 1)
        run.kill(loop)                                    # every process in the container stops, the tool included
        loop = start_loop()
        time.sleep(90)
        marks = json.loads((work / "tool_progress.json").read_text())
        # What the owner is shown (shard/show-hold.sh prints this file) must be the command that works.
        shown = (work / "hold.txt").read_text() if (work / "hold.txt").exists() else ""
        command = re.search(r"shard/resolve-tool-call\.sh (\S+) (\d+) (\S+) ran", shown)
        requests, responses, receipts, text = run.counts(scenario, step, start)
        run.report(scenario, "loop killed during the second tool call: after the restart the first call is not run "
                   "again, the second is not run again, no new request is made for 90 s, and the loop keeps running",
                   running and lines("effect.txt") == ["ran"] and lines("slow.txt") == ["started"]
                   and [mark["state"] for mark in marks["calls"]] == ["finished", "started"]
                   and command is not None and "echo started" in shown
                   and (len(requests), len(receipts)) == (1, 1) and loop.poll() is None,
                   f"{text}; effect.txt {lines('effect.txt')}, slow.txt {lines('slow.txt')}, "
                   f"marks {[(mark['tool'], mark['state']) for mark in marks['calls']]}")
        if message:
            mark = f"HELD-INPUT-{os.getpid()}"
            loop.stdin.write(f"failure-test-step:{step} also include the waiting ones {mark}\n".encode())
            loop.stdin.flush()
            saved = wait_until("the message typed during the hold is in the saved loop state",
                               lambda: mark in (work / "loop_state.json").read_text(), 60, 1)
            stored = run.owner_record("tool-call", *(command.groups() if command else ("", "", "")), statement)
            # The step ends with nop, so the loop would now pause for SLOW_STEP_DELAY (600 s here). The message
            # is already pending, so the next step must start at once and carry it.
            arrived = wait_until("the message reaches the history",
                                 lambda: mark in (work / "experience.json").read_text(), 240)
            wait_until("the request that carries the message is answered", lambda: len(receipts_for(step)) >= 2, 120)
            history = json.loads((work / "experience.json").read_text())
            copies = sum(mark in str(entry.get("content")) for entry in history if entry.get("role") == "user")
            requests, responses, receipts, text = run.counts(scenario, step, start)
            # Two provider receipts do not show that the second request carried the message (Codex's review of
            # the twelfth run): the request records on chain are read, and the mark must be absent from the
            # user messages of the first request and present exactly once in those of the second.
            carried = [request["held_input"].count(mark) for request in requests]
            run.report(scenario, "a message typed during the tool hold is saved before the owner's statement, and "
                       "after the step ends with nop it reaches the history once and the next request, made "
                       "without the pause, carries it once",
                       saved and stored.get("result") == "stored" and arrived and copies == 1 and len(receipts) == 2
                       and carried == [0, 1] and loop.poll() is None,
                       f"{text}; saved during the hold: {saved}; in the history: {copies} time(s); "
                       f"in the user messages of the requests on chain, in order: {carried}; "
                       f"state now {(work / 'loop_state.json').read_text()[:160]}")
            return
        if statement == "did-not-run":
            (work / "go").touch()                         # the call, when it is run again, ends at once
        stored = run.owner_record("tool-call", *(command.groups() if command else ("", "", "")), statement)
        # The step is complete when its results are saved and its stored attempt is released. The restarted
        # loop still knows that the step is work for a user, so it goes on to the next step at once: a second
        # request reaches the provider (before dort/if kept the task type across a restart, it paused here).
        completed = wait_until("the step's stored attempt is released and the next request is made",
                               lambda: len(receipts_for(step)) >= 2, 400)
        wait_until("the next step's response is finalized",
                   lambda: len([r for r in run.step_records(step, start)[1] if r["kind"] == "response"]) == 2, 300)
        history = (work / "experience.json").read_text()
        saved = json.loads(history)
        results = [message["content"] for message in saved if message.get("role") == "tool"]
        expected = ["started"] if statement == "ran" else ["started", "started", "done"]
        requests, responses, receipts, text = run.counts(scenario, step, start)
        run.report(scenario, f"after the owner's statement \"{statement}\" the step is completed and the loop goes on: "
                   + ("the call is not run and its result is recorded as not observed" if statement == "ran"
                      else "the call is run once more"),
                   stored.get("result") == "stored" and completed and lines("effect.txt") == ["ran"]
                   and lines("slow.txt") == expected and len(results) >= 2
                   and ("OUTCOME NOT OBSERVED" in results[1]) == (statement == "ran")
                   and not (work / "hold.txt").exists() and len(receipts) == 2 and loop.poll() is None,
                   f"{text}; effect.txt {lines('effect.txt')}, slow.txt {lines('slow.txt')}; {len(results)} tool "
                   f"results saved, the second: {results[1][:90] if len(results) > 1 else None!r}; owner's record "
                   f"{stored.get('deploy_id', stored)[:16]}")
    finally:
        run.kill(loop)
        run.kill(bridge)


SCENARIOS = {"control": control, "caller-killed": caller_killed_mid_wait, "provider-hangs-up": provider_hangs_up,
             "bridge-killed": bridge_killed_after_provider_accepted, "stopped-before-save": caller_stopped_before_save,
             "superseded-before-answer": superseded_before_answer,
             "repeat-without-supersede": repeat_without_supersede,
             "loop-unknown-outcome": loop_unknown_outcome, "loop-bounds": loop_bounds,
             "loop-tool-interrupted-ran": lambda run: loop_tool_interrupted(run, "ran"),
             "loop-tool-interrupted-did-not-run": lambda run: loop_tool_interrupted(run, "did-not-run"),
             "loop-tool-interrupted-ran-message": lambda run: loop_tool_interrupted(run, "ran", message=True),
             "callers-node-lost": callers_node_lost, "bridges-node-lost": bridges_node_lost,
             "third-node-lost": third_node_lost, "unanswered-past-validity": unanswered_past_validity}


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--if-checkout", type=Path, required=True, help="checkout of the first project (dort/if)")
    parser.add_argument("--only", nargs="+", choices=SCENARIOS, help="run only these scenarios")
    parser.add_argument("--work", type=Path, help="directory for logs and state (default: a new temporary directory)")
    arguments = parser.parse_args()
    work = arguments.work or Path(tempfile.mkdtemp(prefix="chain-failure-tests-"))
    work.mkdir(parents=True, exist_ok=True)
    ThreadingHTTPServer.daemon_threads = True   # a delayed answer must not keep the script alive
    server = ThreadingHTTPServer(("127.0.0.1", PROVIDER_PORT), Provider)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    run = Run(arguments.if_checkout.resolve(), work.resolve())
    try:
        for name in arguments.only or SCENARIOS:
            print(f"--- {name}", flush=True)
            SCENARIOS[name](run)
    finally:
        leftover = subprocess.run(["docker", "ps", "-q", "--filter", f"name=failure-test-.*-{os.getpid()}-"],
                                  capture_output=True, text=True).stdout.split()
        if leftover:
            subprocess.run(["docker", "kill"] + leftover, capture_output=True)
        (work / "results.json").write_text(json.dumps({"results": run.results, "receipts": Provider.receipts}, indent=1))
    print(f"logs and results kept in {work}")
    return 0 if all(result["holds"] for result in run.results) else 1


if __name__ == "__main__":
    sys.exit(main())
