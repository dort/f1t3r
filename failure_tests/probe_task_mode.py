"""Stop after input, during the wait after nop, and after that wait.

Run only the two state-update sections from the trusted sibling loop.
No startup, credentials, tool, real chat, payment, sleeps or disk state.
"""
import argparse
import ast
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace as Row


class Stopped(Exception):
    pass


def sections(source):
    loop, = [node for node in ast.parse(source).body if isinstance(node, ast.While)]
    step, = [t for t in loop.body if isinstance(t, ast.Try)]
    body = step.body
    lines = [ast.unparse(n).splitlines()[0] for n in body]
    first = lines.index("event_append, user_task = pending_event_append")
    end = lines.index("history_checkpoint = len(experience)", first)
    finish = lines.index("save_experience(experience)", end)

    def segment(stmts):
        return compile(ast.Module(stmts, type_ignores=[]), "iter/iter.py", "exec")

    return segment(body[first:end]), segment(body[finish:])


def trial(source, stop):
    intake, finish = sections(source)
    saved = dict(autonomous_steps=1, new_burst=False, post_task_mode=True,
                 pending_event_append=(["message"], True), automatic_supersedes=0)

    def save():
        saved.update({field: deepcopy(scope[field]) for field in saved})

    def pause(*args):
        if stop == "waiting":
            raise Stopped
        return [], False

    scope = dict(saved, experience=[], channel_errors=[], message_text=str,
                 tui=Row(incoming=lambda *_: None, status=lambda *_: None),
                 prefix_message=lambda e, _: e, get_current_time=lambda: "now",
                 save_experience=lambda *_: None, save_loop_state=save,
                 utils=Row(release_attempt=lambda: None), slow_wait_for_input=pause,
                 message=Row(tool_calls=[Row(function=Row(name="nop"))]),
                 tool_progress=[dict(state="finished", tool="nop", failed=False, content="ok")],
                 receive=lambda *_: ([], False))
    exec(intake, scope)
    if stop != "intake":
        try:
            exec(finish, scope)
        except Stopped:
            pass
    scope.update(deepcopy(saved))
    exec(intake, scope)
    return saved["new_burst"], saved["post_task_mode"], scope["post_task_mode"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--if-checkout", type=Path, default=Path(__file__).resolve().parents[2] / "if")
    source = (parser.parse_args().if_checkout / "iter/iter.py").read_text()
    failed = False
    for stop in ("intake", "waiting", "finished"):
        burst, prior, post = trial(source, stop)
        ok = post == (stop != "intake")
        print("PASS" if ok else "FAIL", f"{stop}: saved new_burst={burst}, post_task_mode={prior}, "
              f"resumed as {'autonomous' if post else 'user'}")
        failed |= not ok
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
