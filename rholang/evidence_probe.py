"""Change a deadline under a pending ticket. Exercise the separate four-role reference."""
from contextlib import contextmanager
from threading import Lock

from . import compare_worker, evidence, learn, learn_probe, mm2, recover_probe
from .deploy import digest
from .probe import require


class Ledger(learn_probe.Ledger):
    """Model a service able to exclude writes until the synchronous local receipt."""

    def __init__(self):
        super().__init__()
        self.boundary = Lock()

    def update(self, key, status, due):
        if not self.boundary.acquire(blocking=False):
            raise BlockingIOError("ledger busy during activation")
        try:
            return super().update(key, status, due)
        finally:
            self.boundary.release()

    @contextmanager
    def activation(self, view, run, read):
        """The runner starts with a fresh observation, without the earlier service pages."""
        require(view["run"] == run and view["kind"] == "Observed" and view["details"][0] == read,
                "wrong activation observation")
        progress = view["state"][2]
        require(progress[:1] == ["Compared"] and progress[4], "no authorized comparison")
        decision, _ = progress[4]
        with self.boundary:
            rows = compare_worker.complete_rows(self.pages(size=1))
            yield ["Activate", decision, evidence.BUILD, rows]


def exercise(issue, choice, check_program=None, *, run, replay=False):
    require(choice in learn.MODES, "unknown owner choice")
    ledger = Ledger()
    issue("owner", None)
    learn_probe.turn(issue, ledger, ["A", "Active", "Now"], "first")
    state, _ = learn_probe.turn(issue, ledger, ["B", "Waiting", "Later"], "second")
    lessons = []

    def quiet(actor, signal, kind, expected=None):
        receipt, identity = issue(actor, signal)
        require(receipt["kind"] == kind and receipt["effect"] == ["Quiet"], f"expected {kind}")
        if expected is not None:
            require(receipt["state"] == expected, f"{kind} changed the wrong state")
        return receipt["state"], identity

    for goal in learn.TARGETS:
        review, drafts = learn_probe.propose(issue, state[1], goal, check_program)
        ticket = review[2][0]
        # The owner compiles the reviewed draft independently of the runner.
        candidate = mm2.compile_program(drafts[-1]["source"])
        lesson = dict(goal=goal, ticket=ticket, drafts=drafts, attempts=[],
                      source_sha256=digest(drafts[-1]["source"]))
        lessons.append(lesson)
        quiet("owner", ["Decide", ticket, "Replace"], "Ignored", review)
        if choice == "Keep":
            quiet("owner", ["Decide", ticket, choice], "Kept", [*review[:2], []])
            break

        # First obtain a valid comparison. Change only the last row's due date.
        # Restore the fixture after refusal to test a fresh trial under the same ticket.
        for drift in (True, False):
            view, read = issue("agent", ["Inspect"])
            job = dict(run=run, ticket=ticket, receipt=view, deploy=read, pages=ledger.pages(size=1), attest=True)
            result = recover_probe.comparison(job, replay=replay, discard=False)
            require((result["run"], result["ticket"], result["observation"]) == (run, ticket, read),
                    "wrong comparison response")
            require(result["source_sha256"] == lesson["source_sha256"], "runner reconstructed another draft")
            compared, report = quiet("runner", result["signal"], "Compared")
            if drift:
                ledger.update("B", "Waiting", "Now")
            else:
                quiet("owner", old_decision, "Ignored", compared)
            decide = ["Decide", ticket, choice, report, candidate]
            authorized, decision = quiet("owner", decide, "Authorized")
            require(authorized[:2] == review[:2], "authorization activated early")
            fresh, read = issue("agent", ["Inspect"])
            if not drift:
                quiet("runner", old_activation, "Ignored", authorized)
            verdict = "Stale" if drift else "Adopted"
            with ledger.activation(fresh, run, read) as activate:
                require(activate[1] == decision, "wrong owner decision")
                state, _ = quiet("runner", activate, verdict, review if drift else None)
            lesson["attempts"].append(dict(copies=result["copies"], report=report, decision=decision,
                                           tested=result["signal"][2][3], current=activate[3], verdict=verdict))
            quiet("runner", activate, "Ignored", state)
            quiet("owner", decide, "Ignored", state)
            if drift:
                old_decision, old_activation = decide, activate
                ledger.update("B", "Waiting", "Later")

        require(state[1] == review[1] + [review[2] + [choice]], "wrong adoption")
        state, outcome = learn_probe.turn(issue, ledger, goal, goal)
        require(outcome["invoked"] == (choice == "Augment") and outcome["result"] == ledger.answer(goal)
                and outcome["evidence"] == outcome["result"], "wrong query after activation")
        lesson["outcome"] = outcome["result"]
    return dict(choice=choice, lessons=lessons, installed=mm2.source(learn.program(state[1])) if state[1] else "")


if __name__ == "__main__":
    learn_probe.main(protocol="evidence")
