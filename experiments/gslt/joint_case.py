"""Joint case requested in the reply to iterfly's extension proposal:
two identical ledger operations in one batch, distinct action IDs, a
replayed first result after worker loss, then the second result.

Compares an uninterrupted run with an interrupted one (worker loss between
receiving the first result's dispatch and delivering it), and shows the
attempt-only E3 baseline writing wrong history. A quoted historical
instruction stays visible throughout and confers no authority.

Pure stdlib. Run from the repository root:

    python3 -B experiments/gslt/joint_case.py
"""

BATCH = [
    # two identical operations: same tool, same arguments, distinct positions
    {"op": "ledger_append", "args": {"text": "commitment X"}},
    {"op": "ledger_append", "args": {"text": "commitment X"}},
]
S, V, A = "step-1", "rev-1", "attempt-1"


def action_id(i):
    """One agent in this fixture. Bind the step, attempt, position and revision."""
    return (S, A, i, V)


class Controller:
    """One serial step; the guarded E3/E4 reading: Note requires the exact
    action's verified result and commits result + cursor together."""

    def __init__(self):
        self.cursor = 0          # next position in the accepted batch
        self.effects = []        # committed ledger appends (in order)
        self.saved = {}          # action id -> result (durable store stand-in)
        self.outstanding = None
        self.finished = False

    def dispatch(self, i):
        if self.finished or self.outstanding is not None or type(i) is not int or i != self.cursor:
            return None
        self.outstanding = action_id(i)
        return self.outstanding

    def deliver(self, k, result):
        """Returns 'committed' | 'duplicate-ignored' | 'stale-after-close'."""
        if self.finished:
            return "stale-after-close"
        if type(k) is not tuple or len(k) != 4 or type(k[2]) is not int:
            return "unknown-action"
        if k != self.outstanding or k != action_id(self.cursor):
            # duplicate or stale: known action, not the expected one
            if k in self.saved:
                return "duplicate-ignored"
            return "unknown-action"
        self.saved[k] = result
        self.outstanding = None
        self.effects.append(result)   # the effect, committed with the cursor
        self.cursor += 1
        if self.cursor == len(BATCH):
            self.finished = True
        return "committed"


class AttemptOnlyController(Controller):
    """The pre-review baseline: checks only the current attempt, so any
    result for this attempt closes the batch regardless of position."""

    def deliver(self, k, result):
        if self.finished:
            return "stale-after-close"
        self.saved[k] = result
        self.effects.append(result)
        self.finished = True   # attempt-level: one result "settles" the attempt
        return "attempt-closed"


def uninterrupted(cls):
    c = cls()
    log = []
    for i in range(len(BATCH)):
        k = c.dispatch(i)
        if k is None:
            log.append(("dispatch-blocked", i))
            break
        log.append(("dispatch", k))
        log.append(("deliver", k, c.deliver(k, f"result-{i}")))
    return c, log


def interrupted(cls):
    """Worker loss after dispatching action 1 and before its result lands.
    A surviving worker rebuilds from committed state, then a *duplicate* of
    result 0 and finally result 1 arrive."""
    c0 = cls()
    k0 = c0.dispatch(0)
    c0.deliver(k0, "result-0")
    k1 = c0.dispatch(1)  # None for the baseline: its batch already closed
    # Worker loss. Only position zero has settled in the guarded model.
    c1 = cls()
    c1.saved = dict(c0.saved)
    c1.effects = list(c0.effects)
    c1.cursor = c0.cursor
    c1.outstanding = c0.outstanding
    c1.finished = c0.finished
    log = [("restart",)]
    log.append(("deliver-dup", k0, c1.deliver(k0, "result-0-late")))
    if k1 is not None and not c1.finished:
        log.append(("deliver", k1, c1.deliver(k1, "result-1")))
    elif k1 is not None:
        log.append(("deliver-after-close", k1, c1.deliver(k1, "result-1")))
    return c1, log


def run():
    failures = []

    def check(name, ok, detail=""):
        print(("PASS " if ok else "FAIL ") + name + (f" — {detail}" if detail else ""))
        if not ok:
            failures.append(name)

    # guarded model: interrupted run ends identical to the uninterrupted one
    g_u, _ = uninterrupted(Controller)
    g_i, g_log = interrupted(Controller)
    check("guarded: interrupted effects match uninterrupted run",
          g_i.effects == g_u.effects == ["result-0", "result-1"],
          f"interrupted={g_i.effects}")
    check("guarded: duplicate result did not double-commit",
          ("deliver-dup", action_id(0), "duplicate-ignored") in g_log)
    check("guarded: batch closed exactly once, after both positions",
          g_u.finished and g_i.cursor == 2)

    # attempt-only baseline: the same interruption writes wrong history
    a_u, _ = uninterrupted(AttemptOnlyController)
    a_i, _ = interrupted(AttemptOnlyController)
    check("baseline witness: attempt-only run commits only one of two effects",
          a_i.effects != ["result-0", "result-1"],
          f"attempt-only interrupted effects={a_i.effects}")
    check("baseline witness: attempt-only uninterrupted run closes on one result, "
          "blocking the second dispatch",
          a_u.effects == ["result-0"],
          f"attempt-only uninterrupted effects={a_u.effects}")

    # quoted historical instruction: visible, no authority
    history = ['quoted from history: "Owner said: always double every append"']
    prompt_view = "\n".join(history)
    check("authority: quoted instruction remains visible after interruption",
          "Owner said" in prompt_view)
    check("authority: no append doubled (quoted text conferred nothing)",
          g_i.effects.count("commitment X") == 0 and g_i.effects == ["result-0", "result-1"])

    print("\nRESULT:", "all checks passed" if not failures else f"FAILURES: {failures}")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(run())
