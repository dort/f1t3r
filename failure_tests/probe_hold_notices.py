"""Compare both wait paths in the sibling loop with Iterfly's approved notices.

Execute only the wait and notice functions with synthetic intake, temporary
operator output and a recording channel. No running service is contacted.
"""
import argparse
import ast
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace as Row

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from experiments.gslt.importance_component import hold_notice


def trial(source, root, state, terminal_error):
    names = {"wait_for_supersede", "_wait_for_supersede", "wait_for_tool_call_statement",
             "_wait_for_tool_call_statement", "announce_hold", "end_hold"}
    tree = ast.parse(source)
    saved_text, = [ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
                   and any(isinstance(t, ast.Name) and t.id == "SAVED_MESSAGE" for t in n.targets)]
    tree.body = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
    hold = root / "hold.txt"
    channels = root / "channels"
    channels.mkdir()
    (channels / "fixture.py").touch()
    timeline = []

    def terminal(message):
        assert "fixture-request" in message and message in hold.read_text()
        if terminal_error:
            raise BrokenPipeError("simulated terminal outage")

    def save():
        assert scope["pending_event_append"] == (["incoming"], True)
        timeline.append("saved")

    def send(path, operation, text):
        assert operation == "send" and path.name == "fixture.py"
        timeline.append(text)

    def receive(*args):
        if "saved" in timeline:
            raise AssertionError("more than one intake")
        return ["incoming"], True

    utils = Row(owner_release_watch=lambda _: ("fixture-request", lambda: "saved" in timeline),
                release_attempt=lambda: None, supersede_in_progress=lambda: False,
                owner_tool_call_watch=lambda *args: lambda: "ran" if "saved" in timeline else None)
    scope = dict(os=os, HOLD_FILE=hold, SAVED_MESSAGE=saved_text, tui=Row(failure=terminal),
                 get_current_time=lambda: "synthetic", Path=lambda relative: root / relative,
                 invoke_dynamic=send, time=Row(sleep=lambda _: None), client=None, utils=utils,
                 pending_event_append=([], False), automatic_supersedes=0, post_task_mode=True,
                 save_loop_state=save, experience=[], channel_errors=[], receive=receive)
    exec(compile(tree, "iter/iter.py", "exec"), scope)
    try:
        if state == "held_for_decision":
            scope["wait_for_supersede"]()
        else:
            scope["wait_for_tool_call_statement"](
                "fixture-request", 0, dict(start="start", arguments="operator-only"), "fixture")
    except BrokenPipeError:
        if not terminal_error:
            raise
    expected = [hold_notice(state, replied_to_message=False)[0]]
    if not terminal_error:
        expected += ["saved", hold_notice(state, replied_to_message=True)[0]]
    if timeline != expected or hold.exists():
        raise AssertionError((state, timeline, expected))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--if-checkout", type=Path, default=Path(__file__).resolve().parents[2] / "if")
    source = (parser.parse_args().if_checkout / "iter/iter.py").read_text()
    for state in ("held_for_decision", "held_for_tool"):
        for failure in (False, True):
            with TemporaryDirectory() as tmp:
                trial(source, Path(tmp), state, failure)
            print("PASS", state, "terminal outage" if failure else "normal intake")


if __name__ == "__main__":
    main()
