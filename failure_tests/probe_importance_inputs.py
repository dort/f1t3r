"""Characterize proposal paths in dort/if after the owner dropped the repeat on a new message
(the revision after 8d151e7), before the importance change.

Load only the real wait functions from a trusted sibling checkout. No loop startup,
signing, provider, node, persistent writes, real message or network. This describes
the old policy, not the acceptance test for an installed importance component.
"""
import argparse
import ast
from pathlib import Path
from types import SimpleNamespace


def trial(source, *, incoming=True, spent=0, owner=False, user_work=False, refused=False):
    tree = ast.parse(source)
    tree.body = [node for node in tree.body if isinstance(node, ast.FunctionDef)
                 and node.name in ("wait_for_supersede", "_wait_for_supersede")]
    proposals, saved, received, releases, notices = [], [], [], [], []

    def receive(*args):
        if received:
            raise AssertionError("expected one arrival at most")
        received.append("unrelated")
        return list(received), incoming

    def supersede(client, reason):
        proposals.append(reason)
        return not refused

    def save():
        events, task = scope["pending_event_append"]
        saved.append((events.copy(), task, scope["automatic_supersedes"]))

    def notice(*args):
        if received:
            expected = (received, incoming, scope["automatic_supersedes"])
            if not saved or saved[-1] != expected:
                raise AssertionError("arrival or task flag was not saved before the notice")
        notices.append(bool(received))

    # Release the hold as owner after one arrival if the loop made no proposal.
    utils = SimpleNamespace(owner_release_watch=lambda client: ("original", lambda: owner or bool(received)),
                            supersede_in_progress=lambda: False, supersede_attempt=supersede,
                            release_attempt=lambda: releases.append("owner"))
    scope = dict(utils=utils, time=SimpleNamespace(sleep=lambda _: None), client=None,
                 Path=lambda _: SimpleNamespace(glob=lambda pattern: []),
                 announce_hold=notice, end_hold=lambda: None,
                 receive=receive, experience=[], channel_errors=[], save_loop_state=save,
                 pending_event_append=([], False), automatic_supersedes=spent,
                 post_task_mode=not user_work)
    exec(compile(tree, "iter/iter.py", "exec"), scope)
    scope["wait_for_supersede"]()
    if received and notices != [False, True]:
        raise AssertionError("expected an initial notice and one after the saved arrival")
    return proposals, releases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--if-checkout", type=Path, default=Path(__file__).resolve().parents[2] / "if")
    source = (parser.parse_args().if_checkout / "iter/iter.py").read_text()
    for label, options, expected in (
        ("owner first", dict(owner=True), ([], ["owner"])),
        ("user work at entry", dict(user_work=True), (["blocked-user-task"], [])),
        ("later input after refusal", dict(user_work=True, refused=True), (["blocked-user-task"], ["owner"])),
        ("later non-user event", dict(incoming=False), ([], ["owner"])),
        ("later user input, allowance spent", dict(spent=1), ([], ["owner"])),
        # The owner's decision of 2026-12-26, on Codex's recommendation: a later message's arrival does not
        # qualify the older request for a repeat. Through dort/if 8d151e7 this row was (["new-user-input"], []).
        ("later user input, allowance unused", {}, ([], ["owner"])),
    ):
        actual = trial(source, **options)
        if actual != expected:
            raise AssertionError(f"behaviour changed at {label}: {actual!r}")
        print(label, actual)


if __name__ == "__main__":
    main()
