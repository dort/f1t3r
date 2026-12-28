"""Can input acknowledged during a tool hold survive completion and the next wait?

Run with python3 -B -m failure_tests.probe_held_input from f1t3r. Only the
selected loop fragments run. The channel, owner statement, tool, time and
progress marks are synthetic. History and pacing files live in a temporary
directory. A missing or duplicated message, or a slow wait despite
pending input, gives a nonzero exit.
"""
import argparse
import ast
from contextlib import chdir
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from types import SimpleNamespace as Row

from . import probe_iter_batch, probe_task_mode

REFERENCE = "9613078fac2f543ce839a00779b81b732ed920f5"


def fragments(repo, revision):
    source = subprocess.check_output(["git", "-C", repo, "show", f"{revision}:iter/iter.py"], text=True)
    names = {"wait_for_tool_call_statement", "_wait_for_tool_call_statement", "announce_hold", "end_hold",
             "save_loop_state", "save_experience", "slow_wait_for_input", "prefix_message", "message_text"}
    selected = []
    for node in ast.parse(source).body:
        if isinstance(node, ast.FunctionDef) and node.name in names:
            selected.append(node)
        if isinstance(node, ast.Assign) and ast.unparse(node.targets[0]) in ("HOLD_FILE", "SAVED_MESSAGE"):
            selected.append(node)
    functions = compile(ast.Module(selected, type_ignores=[]), "iter/iter.py", "exec")
    batch = probe_iter_batch.fragment(repo, revision, "iter/iter.py")
    intake, _ = probe_task_mode.sections(source)
    return functions, batch, intake


def trial(code, case, boundary, limit, delay):
    functions, batch, intake = code
    Path("channels").mkdir()
    Path("channels/fixture.py").touch()
    event = dict(role="user", content="include-waiting")
    arrivals = [([event], True)]
    if boundary == "later":
        arrivals.append(([dict(role="user", content="later")], False))
    statements = iter([None, "ran"])
    notices, calls = [], []

    def read_state():
        return json.loads(Path("loop_state.json").read_text())

    def invoke(target, operation, *args):
        if operation == "send":
            notices.append(args[0])
            if len(notices) == 2:
                assert read_state()["pending_event_append"] == [[event], True]
            return
        calls.append(target)
        return {"ok": case != "failed-nop", "result": "ok", "error": "failed"}

    waited = False

    def wait(_):
        nonlocal waited
        waited = True
        assert read_state()["pending_event_append"] == [[event], True]

    def ignore(*args):
        pass

    def setting(key, default):
        return str(limit) if key == "MAX_FAST_STEPS" else default

    names = ["send", "nop"] if case in ("nop", "failed-nop") else ["send"]
    tools = [Row(id=name, function=Row(name=name, arguments="{}")) for name in names]
    mark = dict(tool="send", state="started", start="first", arguments="{}", revision="v1")
    utils = Row(stored_request=lambda _: ("request",), load_tool_progress=lambda _: [mark],
                repeat_safe=lambda *_: False, owner_tool_call_watch=lambda *_: lambda: next(statements),
                tool_revision=lambda _: "v1", save_tool_progress=ignore, release_attempt=ignore)
    scope = dict(
        message=Row(tool_calls=tools, model_dump=lambda **_: {"role": "assistant"}),
        tui=Row(wait=wait, tool_call=ignore, incoming=ignore, status=ignore, failure=ignore),
        receive=lambda *_: arrivals.pop(0) if arrivals else ([], False), invoke_dynamic=invoke,
        os=Row(getenv=setting, urandom=bytes, replace=os.replace, unlink=os.unlink),
        utils=utils, client=None, Path=Path, json=json, time=Row(sleep=ignore), get_current_time=lambda: "now",
        INOPS={name: (name,) for name in names}, MAX_TOOL_OUTPUT_CHARS=100, KEEP_REASONING_IN_EPISODE=False,
        SLOW_STEP_DELAY=delay, experience=[], channel_errors=[], pending_event_append=([], False),
        user_task=False, post_task_mode=case == "autonomous", autonomous_steps=19 if case == "step20" else 0,
        new_burst=False, automatic_supersedes=0)
    exec(functions, scope)
    # A repaired loop skips the slow wait entirely with pending input.
    # Stop on the completion save itself so both revisions take this cut.
    save = scope["save_loop_state"]

    def stop_after_save():
        save()
        raise probe_task_mode.Stopped

    def release():
        scope["save_loop_state"] = stop_after_save

    if boundary == "stop":
        utils.release_attempt = release
    try:
        exec(batch, scope)
    except probe_task_mode.Stopped:
        assert boundary == "stop"
        scope["save_loop_state"] = save
    else:
        assert boundary != "stop", "missed the completion save"
    assert len(notices) == 2 and notices[-1] == notices[0] + scope["SAVED_MESSAGE"]
    assert calls == names[1:] and "OUTCOME NOT OBSERVED" in scope["tool_progress"][0]["content"]

    # Restore both saves made by the step. Two intake passes allow a
    # later event to remain with the channel until the first is consumed.
    scope.update(read_state())
    scope["experience"] = json.loads(Path("experience.json").read_text())
    assert all(row["role"] != "user" for row in scope["experience"])
    pending = scope["pending_event_append"]
    exec(intake, scope)
    user_task = scope["user_task"]
    exec(intake, scope)
    history = json.loads(Path("experience.json").read_text())
    seen = [row["content"].removeprefix("Step now: ") for row in history if row["role"] == "user"]
    return [e["content"] for e in pending[0]], user_task, seen, waited


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--if-checkout", type=Path, default=probe_iter_batch.ROOT / "if")
    parser.add_argument("--revision", default=REFERENCE)
    parser.add_argument("--pacing", nargs=2, type=int, default=(20, 1), metavar=("MAX_FAST_STEPS", "SLOW_STEP_DELAY"),
                        help="simulate these settings without sleeping")
    args = parser.parse_args()
    limit, delay = args.pacing
    if limit <= 0 or delay < 0:
        parser.error("the step limit must be positive and the delay nonnegative")
    repo = args.if_checkout.resolve()
    revision = subprocess.check_output(["git", "-C", repo, "rev-parse", "--verify", "--end-of-options",
                                        args.revision + "^{commit}"], text=True).strip()
    print("if", revision, f"{limit=} {delay=}")
    code = fragments(repo, revision)
    failed = 0
    for case in ("user", "failed-nop", "autonomous", "step20", "nop"):
        boundaries = ["empty", "later"]
        if case in ("autonomous", "nop") or (case == "step20" and limit <= 20):
            boundaries.append("stop")
        for boundary in boundaries:
            with TemporaryDirectory() as directory, chdir(directory):
                pending, task, seen, waited = trial(code, case, boundary, limit, delay)
            expected = ["include-waiting"] + (["later"] if boundary == "later" else [])
            ok = task and seen == expected and not waited
            print("PASS" if ok else "FAIL", case, boundary, f"{pending=} {task=} {seen=} {waited=}")
            failed += not ok
    return int(bool(failed))


if __name__ == "__main__":
    raise SystemExit(main())
