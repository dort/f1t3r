"""F4 comparison with the pinned if batch loop. Run as a module from f1t3r.

The first call rewrites the file behind an offered open_tasks path. Discovery,
batch handling, revision reads and progress marks come from if. The model,
metadata, edit and local MM2 evaluator are synthetic. No file is executed
as a tool. All writes go to a temporary directory.
"""
import ast
from contextlib import chdir
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from rholang import mm2, task_tool
from . import probe_iter_batch

REFERENCE = "cb9aac38aaad4c81f91025dc0de7a318a7f2e0f4"
ROWS = [["A", "open"], ["B", "done"], ["C", "waiting"]]


class Stopped(Exception):
    pass


def fragments():
    parts = []
    for path, names in (("iter/iter.py", ("load_tools", "native_tools")),
                        ("iter/utils.py", ("tool_revision", "load_tool_progress", "save_tool_progress"))):
        source = subprocess.check_output(["git", "-C", probe_iter_batch.ROOT / "if", "show", f"{REFERENCE}:{path}"])
        parts.extend(n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef) and n.name in names)
    return (compile(ast.Module(parts, type_ignores=[]), "if batch functions", "exec"),
            probe_iter_batch.fragment("if", REFERENCE, "iter/iter.py"))


def trial(functions, batch, edit, cut, *, restore=False, reverse=False):
    Path("tools").mkdir()
    Path("tools/edit.py").touch()
    tool = Path("tools/open_tasks.py")
    original = [["Include", [["Status", "open"]]]]
    replacement = original + [["Include", [["Status", "waiting"]]]]
    if reverse:
        replacement.reverse()
    tool.write_text(mm2.source(original))
    calls, revisions = [], []

    def invoke(path, operation):
        if operation == "__tool_metadata__":
            description = "edit" if path != tool else "open" if read() == original else "open and waiting"
            return dict(ok=True, result=dict(description=description, parameters=[]))
        assert operation == "run"
        calls.append(path.stem)
        if path == tool:
            return dict(ok=True, result=task_tool.select(read(), ROWS)[1])
        tool.write_text(mm2.source(replacement if edit else original))
        return dict(ok=True, result="saved")

    def read():
        return mm2.compile_program(tool.read_text())

    scope = dict(Path=Path, os=os, json=json, MAX_TOOLS=10, invoke_dynamic=invoke,
                 TOOL_PROGRESS_FILE="tool_progress.json")
    exec(functions, scope)
    offered = scope["load_tools"]()[0]
    description = scope["native_tools"](offered)[1]["function"]["description"]
    revision = scope["tool_revision"](tool)

    def save(request, marks):
        scope["save_tool_progress"](request, marks)
        if marks[-1]["state"] == "started" and len(marks) == 2:
            revisions.append(marks[-1]["revision"])
        if marks[-1]["state"] == "finished" and len(marks) == cut:
            raise Stopped()

    def ignore(*args):
        pass

    def run(tools):
        requests = [SimpleNamespace(id=name, function=SimpleNamespace(name=name, arguments="{}"))
                    for name in ("edit", "open_tasks")]
        message = SimpleNamespace(tool_calls=requests, model_dump=lambda **_: dict(role="assistant"))
        utils = SimpleNamespace(stored_request=lambda _: ("request",), load_tool_progress=scope["load_tool_progress"],
                                tool_revision=scope["tool_revision"], save_tool_progress=save, release_attempt=ignore)
        state = dict(message=message, experience=[], client=None, json=json, utils=utils, INOPS=tools,
                     os=SimpleNamespace(getenv=lambda _, default: default, urandom=bytes), invoke_dynamic=invoke,
                     MAX_TOOL_OUTPUT_CHARS=200, KEEP_REASONING_IN_EPISODE=False, tui=SimpleNamespace(tool_call=ignore),
                     get_current_time=lambda: "now", save_experience=ignore, save_loop_state=ignore,
                     user_task=True, post_task_mode=False, autonomous_steps=0, new_burst=False)
        exec(batch, state)
        return state["experience"]

    try:
        history = run(offered)
        assert not cut
    except Stopped:
        if restore:
            # Both finished marks survived. The file reverts before a fresh
            # worker rediscovers tools and rebuilds the interrupted history.
            assert cut == 2 and scope["tool_revision"](tool) == revisions[0]
            tool.write_text(mm2.source(original))
        history = run(scope["load_tools"]()[0])
    assert calls == ["edit", "open_tasks"] == [m["tool_call_id"] for m in history if m["role"] == "tool"]
    assert description == "open" and len(revisions) == 1 and (revisions[0] != revision) == edit
    expected = ["A", "C"] if edit else ["A"]
    assert history[-1]["content"] == "Step now: " + str(expected)
    if restore:
        marks = scope["load_tool_progress"]("request")
        assert len(marks) == 2 and all(m["state"] == "finished" for m in marks)
        assert not scope["load_tool_progress"]("later")
        return revisions[0], (marks, history, tool.read_bytes())
    print(f"edit={edit} stop after {cut or 'neither'} offered={description} result={expected} calls={calls}")


def main():
    functions, batch = fragments()
    print("if", REFERENCE)
    for cut in (0, 1, 2):
        for edit in (False, True):
            with TemporaryDirectory() as directory, chdir(directory):
                trial(functions, batch, edit, cut)
    recovered = []
    for reverse in (False, True):
        with TemporaryDirectory() as directory, chdir(directory):
            recovered.append(trial(functions, batch, True, 2, restore=True, reverse=reverse))
    (left, first), (right, second) = recovered
    assert left != right and first == second
    print("Two distinct start revisions, identical finished marks, rebuilt history and restored file.")


if __name__ == "__main__":
    main()
