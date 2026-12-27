"""Compare pinned Iter loop fragments with synthetic calls and a recording tool.

Run from f1t3r with sibling iter and if repositories, or use --if-only
for the pinned if loops alone. Only the tool cap, dispatch, result handling
and pacing run. No upstream imports or services.
"""
import argparse
import ast
import json
from pathlib import Path
import subprocess
from types import SimpleNamespace as Row

ROOT = Path(__file__).resolve().parents[2]
LEGACY_LOOP = "9e00fffa6a13e1a6ddc8d901d5d77706bc6c6fc1"
PINNED_BUILD = "5b555a618b275230c55d3081cec9d5e810398b4b"
OUTCOME_CHECK = "ce03f96ec7b3fafa20199bd66f3443dd6a87be94"
UPGRADE_CHECK = "e23fc7d7b42bda9f96c703ad13e9d3a29ce4d831"
REFERENCES = (
    ("iter", "e1bdd30fad9fb90a48ff4919e22768fad727b6c8", "iter.py"),
    ("if", PINNED_BUILD, "iter/iter.py"),
    ("if", OUTCOME_CHECK, "iter/iter.py"),
    ("if", UPGRADE_CHECK, "iter/iter.py"),
)


def fragment(repo, revision, path):
    source = subprocess.check_output(
        ["git", "-C", ROOT / repo, "show", f"{revision}:{path}"], text=True)
    tree = ast.parse(source)
    limits = [n for n in tree.body if isinstance(n, ast.Assign)
              and ast.unparse(n.targets[0]) in ("MAX_TOOL_CALLS", "MAX_FAST_STEPS")]
    loop, = [n for n in tree.body if isinstance(n, ast.While)]
    step, = [n.body for n in loop.body if isinstance(n, ast.Try)]
    retry, = [n for n in step if isinstance(n, ast.While)]
    # A complete response with a nonempty list reaches the cap and breaks
    # out of the model retry loop. Start there, before processing the calls.
    cap, = [n for n in retry.body if isinstance(n, ast.If) and ast.unparse(n.test) == "message.tool_calls"]
    if not isinstance(cap.body[-1], ast.Break):
        raise ValueError("review the response handling in this revision")
    body = limits + cap.body[:-1] + step[step.index(retry)+1:]
    return compile(ast.Module(body, type_ignores=[]), f"{repo}@{revision}:{path}", "exec")


def observe(code, names, *, steps=0, autonomous=False, fault=None, checkpoint=None, pacing=None, request=""):
    if checkpoint is None:
        checkpoint = {}
    calls = [Row(id=f"{request}c{i}", function=Row(name=name, arguments="{}")) for i, name in enumerate(names)]
    if fault == "invalid":
        calls[0].function.arguments = "[]"
    message = Row(tool_calls=calls, model_dump=lambda **kw: {"role": "assistant"})
    runs, failures, saved, waits = [], [], [], []

    def record(tool, operation):
        runs.append((tool, operation))
        if tool == "nop" and fault == "failed":
            return {"ok": False, "error": "simulated failure"}
        return {"ok": True, "result": "recorded"}

    def save(history):
        checkpoint["history"] = json.dumps(history)
        saved.extend(row["tool_call_id"] for row in history if row["role"] == "tool")

    def mark(request, progress):
        checkpoint["marks"] = json.dumps(progress)

    def wait(*args):
        waits.append((len(runs), len(saved)))
        return [], False

    def ignore(*args):
        pass

    def save_pacing():
        if pacing is not None:
            pacing.update(steps=scope["autonomous_steps"], autonomous=scope["post_task_mode"])

    logger = Row(tool_call=lambda name, args, text, failed: failures.append(failed))
    utils = Row(stored_request=lambda _: (request or "request",),
                load_tool_progress=lambda _: json.loads(checkpoint.get("marks", "[]")),
                tool_revision=lambda _: "v1", save_tool_progress=mark, release_attempt=ignore)
    scope = dict(message=message, experience=json.loads(checkpoint.get("history", "[]")),
                 client=None, json=json, utils=utils, tui=logger, log=logger,
                 os=Row(getenv=lambda name, default: default, urandom=bytes),
                 INOPS={name: (name,) for name in names}, invoke_dynamic=record,
                 MAX_TOOL_OUTPUT_CHARS=100, KEEP_REASONING_IN_EPISODE=False,
                 get_current_time=lambda: "now", save_experience=save, save_loop_state=save_pacing,
                 user_task=False, event_append="", post_task_mode=autonomous, channel_errors=[],
                 autonomous_steps=steps, new_burst=False, slow_wait_for_input=wait)
    exec(code, scope)
    return runs, failures, saved, waits, scope["new_burst"]


def consecutive_failures():
    """Two distinct model answers on the same task, each explicitly asking for nop."""
    code = fragment("if", UPGRADE_CHECK, "iter/iter.py")
    pacing = dict(steps=18, autonomous=False)
    checkpoint = {}
    for step, waits, steps in ((19, [], 19), (20, [(1, 2)], 0)):
        actual = observe(code, ["nop"], request=f"{step}.", fault="failed",
                         checkpoint=checkpoint, pacing=pacing, **pacing)
        expected = ([("nop", "run")], [True], [f"{i}.c0" for i in range(19, step+1)], waits, False)
        marks = json.loads(checkpoint["marks"])
        if (actual != expected or pacing != dict(steps=steps, autonomous=False)
                or len(marks) != 1 or marks[0]["state"] != "finished" or marks[0]["failed"] is not True):
            raise AssertionError((step, actual, pacing, marks))
        # A fresh request carries history and pacing, never the previous request's tool marks.
        checkpoint = {"history": checkpoint["history"]}
        print("if", UPGRADE_CHECK[:7], f"failed nop step {step} waits={waits} renew=False")


def restart_cases(writer, reader):
    before = fragment("if", writer, "iter/iter.py")
    after = fragment("if", reader, "iter/iter.py")
    legacy = writer in (LEGACY_LOOP, PINNED_BUILD)
    for fault in (None, "invalid", "failed"):
        checkpoint = {}
        observe(before, ["nop"], fault=fault, checkpoint=checkpoint)
        for saved in (False, True):
            restart = dict(checkpoint) if saved else {"marks": checkpoint["marks"]}
            runs, errors, ids, waits, renew = observe(after, ["nop"], fault=fault, checkpoint=restart)
            expected = not legacy and fault is None
            case = (writer[:7], reader[:7], fault or "success", f"history={saved}")
            if restart != checkpoint or (runs, ids, waits, renew) != (
                    [], ["c0"], [(0, 1)] if expected else [], expected):
                raise AssertionError((case, restart, runs, ids, waits, renew))
            # Saved history skips the display. Old marks have no failure flag to restore.
            expected_errors = [] if saved else [fault is not None]
            if reader == UPGRADE_CHECK and not legacy and errors != expected_errors:
                raise AssertionError((case, errors))
            print("restart", *case, f"calls={len(runs)} renew={renew} display={errors}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--if-only", action="store_true", help="skip the original iter checkout")
    args = parser.parse_args()
    for repo, revision, path in REFERENCES:
        if args.if_only and repo != "if":
            continue
        code = fragment(repo, revision, path)
        # Preserve the earlier observations alongside the new outcome check.
        name_only = revision not in (OUTCOME_CHECK, UPGRADE_CHECK)
        for case, names, settings, wait, renew in (
            ("nop first", ["nop", "report"], {}, True, True),
            ("nop tenth", ["read"] * 9 + ["nop", "report"], {}, True, True),
            ("nop eleventh", ["read"] * 10 + ["nop"], {}, False, False),
            ("invalid nop", ["nop"], {"fault": "invalid"}, name_only, name_only),
            ("failed nop", ["nop"], {"fault": "failed"}, name_only, name_only),
            ("user step 20", ["read"], {"steps": 19}, True, False),
            ("self-chosen step 1", ["read"], {"autonomous": True}, repo == "if", False),
        ):
            actual = observe(code, names, **settings)
            kept = names[:10]
            invoked = [] if settings.get("fault") == "invalid" else kept
            expected = ([(name, "run") for name in invoked], ["fault" in settings] * len(kept),
                        [f"c{i}" for i in range(len(kept))],
                        [(len(invoked), len(kept))] if wait else [], renew)
            if actual != expected:
                raise AssertionError((repo, revision, case, actual, expected))
            runs, failures, saved, waits, new_burst = actual
            print(repo, revision[:7], case, f"calls={len(runs)} failed={sum(failures)} saved={len(saved)}",
                  f"waits={len(waits)} renew={new_burst}")
    consecutive_failures()
    restart_cases(OUTCOME_CHECK, OUTCOME_CHECK)
    for writer in (LEGACY_LOOP, PINNED_BUILD, OUTCOME_CHECK, UPGRADE_CHECK):
        restart_cases(writer, UPGRADE_CHECK)


if __name__ == "__main__":
    main()
