"""Separate MM2 experiment. Only a runner read after the owner's choice can activate a rule."""
import json
from pathlib import Path

from . import gslt, learn, learn_probe, learn_worker, recover
from .bound import LOCAL_KEYS
from .deploy import digest

KEYS = dict(LOCAL_KEYS, runner="04" + "4" * 128)
# Pin the comparison implementation by content, independent of its checkout path.
FILES = ("compare_worker.py", "evidence.py", "evidence_probe.py", "gslt.py", "iter_rules.json",
         "learn.py", "learn_probe.py", "learn_worker.py", "mm2.py", "probe.py", "deploy.py")
BUILD = digest(json.dumps([[name, digest(Path(__file__).with_name(name).read_text())] for name in FILES]))
SUITE = digest(json.dumps([learn.CASES, [learn_probe.script(goal) for goal in learn.TARGETS]]))


def counts(before, after):
    """Expected turns, model requests and tool requests in the fixed conversation script."""
    return [["Keep", "13", "26", str(before)], ["Augment", "13", "26", str(before)],
            ["Replace", "13", "26", str(after)]]


def install(run, keys):
    inner = recover.contracts()
    if inner.count("contract govern(") != 1:
        raise ValueError("expected one recovery contract")
    inner = inner.replace("contract govern(", "contract resume(")
    wrapper = Path(__file__).with_suffix(".rho").read_text()
    for name, value in (("RUNNER_BUILD", BUILD), ("CASE_VERSION", SUITE), ("OPEN_COUNTS", counts(13, 6)),
                        ("AUGMENT_PARENT", counts(13, 7)), ("REPLACE_PARENT", counts(12, 6))):
        wrapper = wrapper.replace(name, json.dumps(value))
    return gslt.kernel(run, keys, learn.NAMES + ", admit, resume, ledgerRows", inner + wrapper, runner=True)


def report(state, rows, sample, copies):
    """Name the actual ordered instructions, including any installed parent."""
    _, active, pending = state
    candidate = learn.program(active) + pending[2]
    totals = [[mode, *(str(copies[mode][key]) for key in ("turns", "model_requests", "tool_requests"))]
              for mode in learn.MODES]
    return ["Report", state, [BUILD, SUITE, candidate, rows, sample, totals]]


def matches(state, record):
    if not isinstance(record, list) or len(record) != 6:
        return False
    build, suite, candidate, rows, sample, totals = record
    facts, active, (_, goal, delta) = state
    program = learn.program(active) + delta
    latest = learn_worker.latest_rows(facts[3][1])
    expected = [[key, *latest[key]] for key in reversed(latest)]
    # Open appears once more at the end of the Attention script. A previously
    # replaced Open saves one external query on all three branches.
    requests = counts(13, 6)
    if active:
        requests = counts(12, 6) if active[0][3] == "Replace" else counts(13, 7)
    return (build == BUILD and suite == SUITE and candidate == program and rows == expected
            and totals == requests and sample == learn.query(facts, program, goal))


def transition(state, actor, signal, deploy):
    facts, active, progress = state
    compared = progress[:1] == ["Compared"]
    pending = progress[1] if compared else progress
    ignored = "Ignored", state, ["Quiet"], []
    if len(pending) == 3 and facts[1] == ["Turn", ["Rest"]]:
        ticket = pending[0]
        if actor == "owner" and signal == ["Decide", ticket, "Keep"]:
            return "Kept", [facts, active, []], ["Quiet"], []
        if not compared and actor == "runner" and len(signal) == 3 and signal[:2] == ["Report", state]:
            if not matches(state, signal[2]):
                return ignored
            result = ["Compared", pending, deploy, signal[2], []]
            return "Compared", [facts, active, result], ["Quiet"], []
        if compared:
            _, _, report_id, record, approval = progress
            if (actor == "owner" and not approval and len(signal) == 5
                    and signal[:2] == ["Decide", ticket] and signal[2] in ("Augment", "Replace")
                    and signal[3:] == [report_id, record[2]]):
                chosen = [*progress[:4], [deploy, signal[2]]]
                return "Authorized", [facts, active, chosen], ["Quiet"], []
            if (actor == "runner" and approval and len(signal) == 4
                    and signal[:3] == ["Activate", approval[0], BUILD]):
                # The runner must read again after seeing the settled decision.
                # Even a change that leaves the sampled query unchanged invalidates both records.
                if signal[3] != record[3]:
                    return "Stale", [facts, active, pending], ["Quiet"], []
                return recover.transition([facts, active, pending], "owner",
                                          ["Decide", ticket, approval[1]], deploy)

    # Never pass through the recovery controller's unguarded decision.
    if signal[0] in ("Decide", "Report", "Activate"):
        return ignored
    result = recover.transition([facts, active, pending], actor, signal, deploy)
    kind, _, effect, details = result
    if compared and kind in ("Observed", "Ignored"):
        return kind, state, effect, details
    return result


if __name__ == "__main__":
    print(install("0" * 32, KEYS))
