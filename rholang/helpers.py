"""Bounded effects for the isolated demo. No Internet listener or outgoing route."""
import base64
import http.client
import importlib.util
import json
import os
from pathlib import Path
from io import BytesIO


def append(path, record):
    with path.open("a", encoding="utf-8") as out:
        out.write(json.dumps(record, sort_keys=True) + "\n")
        out.flush()
        os.fsync(out.fileno())


def read(path):
    with path.open(encoding="utf-8") as inp:
        return [json.loads(line) for line in inp]


def request_body(run):
    return {"model": "fake", "messages": [{"role": "user", "content": "ping." + run}]}


def completion(run):
    args = json.dumps({"channel": "fixture", "content": "pong." + run})
    call = {"id": "send.0", "type": "function",
            "function": {"name": "send", "arguments": args}}
    return {"id": "synthetic", "object": "chat.completion", "model": "fake",
            "choices": [{"index": 0, "finish_reason": "tool_calls",
                         "message": {"role": "assistant", "content": None, "tool_calls": [call]}}]}


def answer_text(data, run):
    if data != completion(run):
        raise ValueError("unexpected fake-provider answer")
    tool = data["choices"][0]["message"]["tool_calls"][0]
    return json.loads(tool["function"]["arguments"])["content"]


def provider_handler(checkout):
    path = Path(checkout) / "chain_llm" / "fake_provider.py"
    spec = importlib.util.spec_from_file_location("test_provider", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Handler


class Exchange:
    """An in-memory HTTP wire for BaseHTTPRequestHandler and HTTPConnection."""

    def __init__(self):
        self.buffer = BytesIO()

    def sendall(self, data):
        self.buffer.write(data)

    def makefile(self, mode, *args):
        if mode != "rb":
            raise ValueError("expected binary HTTP input")
        data = self.buffer
        data.seek(0)
        self.buffer = BytesIO()
        return data

    def close(self):
        self.buffer.close()


def ask(handler, log, request_id, receipt):
    """Run one HTTP request through the first project's fake provider in memory."""
    run = receipt["run"]
    payload = {"model": "fake", "messages": [{"role": "user", "content": receipt["prompt"]}]}
    data = exchange(handler, log, run, receipt["attempt"], request_id, payload, completion(run))
    return answer_text(data, run)


def exchange(handler, log, run, attempt, request_id, payload, response_body):
    """Closed HTTP fixture shared by the single-turn and revision probes."""
    status, body = exchange_bytes(handler, log, run, attempt, request_id, payload, response_body)
    if status != 200:
        raise ValueError("unexpected fake-provider status")
    return json.loads(body)


def send_request(run, attempt, request_id, payload):
    """Write one POST to its own in-memory wire. The handler has not read it yet."""
    conn = http.client.HTTPConnection("local.invalid")
    conn.sock = Exchange()
    # The versioned worker has already serialized the exact request.
    conn.request("POST", "/chat/completions", payload if isinstance(payload, bytes) else json.dumps(payload),
                 {"Content-Type": "application/json", "X-Session": run,
                  "X-Attempt": str(attempt), "X-Request-Deploy-Id": request_id})
    return conn


def finish_exchange(handler, log, conn, response_body):
    """Deliver the buffered POST and read the fake handler's exact response."""
    handler.responses = [response_body if isinstance(response_body, bytes) else json.dumps(response_body).encode()]
    with log.open("a", encoding="utf-8") as handler.log_file:
        handler(conn.sock, ("127.0.0.1", 0), None)
        response = conn.getresponse()
        return response.status, response.read()


def exchange_bytes(handler, log, run, attempt, request_id, payload, response_body):
    """Keep the status and exact bytes even for a refusal from the in-memory handler."""
    conn = send_request(run, attempt, request_id, payload)
    return finish_exchange(handler, log, conn, response_body)


def send(log, action_id, receipt):
    """Deliver to a file standing in for the addressed chat."""
    append(log, {"run": receipt["run"], "action": action_id, "slot": "send.0",
                 "event": receipt["event"], "route": receipt["route"], "text": receipt["answer"]})


def provider_response(directory, run, request_id):
    provider = read(directory / "provider.jsonl")
    if len(provider) != 1:
        raise ValueError(f"expected one provider receipt, found {len(provider)}")
    p = provider[0]
    if (p["request_deploy_id"] != request_id or p["attempt"] != "1" or p["session"] != run
            or p["path"] != "/chat/completions" or p["has_authorization"] is not False
            or p["status"] != 200
            or json.loads(base64.b64decode(p["body"], validate=True)) != request_body(run)):
        raise ValueError("provider receipt does not match the request and answer")
    return json.loads(base64.b64decode(p["response_body"], validate=True))


def verify_provider(directory, run, request_id):
    return answer_text(provider_response(directory, run, request_id), run)


def verify_inbox(directory, run, action_id):
    if read(directory / "inbox.jsonl") != [
        {"run": run, "action": action_id, "slot": "send.0", "event": "input.1",
         "route": "chat.1", "text": "pong." + run}
    ]:
        raise ValueError("expected one correctly addressed delivery for the accepted action")
    return "SUCCESS"


def verify_effects(directory, run, request_id, action_id):
    verify_provider(directory, run, request_id)
    verify_inbox(directory, run, action_id)
