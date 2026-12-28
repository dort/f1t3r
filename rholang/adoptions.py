"""Recover the writers of active MM2 rules in a separate Samples installation."""
import json
from pathlib import Path

from . import gslt, learn, samples
from .deploy import digest
from .probe import require


def installation(run, keys):
    return _render(samples.installation(run, keys), original=False)


def original_installation(run, keys, recorded_hash):
    """Replay only. The first renderer left Adopted details empty."""
    term = _render(samples.installation(run, keys), original=True)
    require(digest(term) == recorded_hash, "unknown signed term for Adoptions installation")
    return term


def _render(term, *, original):
    if original:
        restore = Path(__file__).with_name("replay") / "adoptions_6b6eae9.rho"
        channels = "ready"
        successor = """for (@reported, @removed <- ready) {
                restore!(after, chosen, waiting, prior, kind, progress, identity, removed)"""
    else:
        restore = Path(__file__).with_suffix(".rho")
        channels = "ready, restored"
        successor = """for (@original, @removed <- ready) {
                restore!(kind, chosen, prior, progress, identity, removed, original, *restored)
              } |
              for (@records, @reported <- restored) {
                cell!(after, chosen, waiting, records)"""
    initial = json.dumps(gslt.initial())
    for old, new in (
        (f"cell!({initial}, [], [])", f"cell!({initial}, [], [], [])"),
        ("checkPairs, runSamples in {", "checkPairs, runSamples, restore in {"),
        ("    contract inspectBook(", restore.read_text() + "\n    contract inspectBook("),
        ('["agent", ["Scripts"]] =>',
         '["agent", ["Adoptions"]] => for (_, @rules, _, @records <<- cell) {\n'
         '          out!("Adoptions", [identity, rules, records])\n'
         '        }\n        ["agent", ["Scripts"]] =>'),
        ('signal.nth(0) == "Scripts"', 'signal.nth(0) == "Scripts" or signal.nth(0) == "Adoptions"'),
        ("@progress <<- cell", "@progress, _ <<- cell"),
        ("@progress <- cell", "@progress, @prior <- cell"),
        # Return the removed book privately. Preserve the public Hear evidence.
        ('if (replacement == "unchanged") { ready!(details) }',
         'if (replacement == "unchanged") { ready!(details, []) }'),
        ('ready!(["Cleared", removed])', 'ready!(["Cleared", removed], [])'),
        ("else { ready!(details) }", "else { ready!(details, removed) }"),
        ("new decision, change, ready in {", f"new decision, change, {channels} in {{"),
        ("for (@reported <- ready) {\n                cell!(after, chosen, waiting)", successor),
    ):
        require(term.count(old) == 1, "unexpected Samples route")
        term = term.replace(old, new)
    return term


def recover(receipt, read, run):
    """Check one verified observation. This cannot count past grants or infer a losing verdict."""
    require(isinstance(receipt, dict), "missing adoption observation")
    details = receipt.get("details")
    require(receipt == dict(run=run, kind="Adoptions", effect=["Quiet"], details=details)
            and isinstance(details, list) and len(details) == 3 and details[0] == read,
            "wrong adoption observation")
    _, active, records = details
    require(isinstance(active, list) and isinstance(records, list)
            and len(active) == len(records) <= len(learn.TARGETS) and [] not in records,
            "incomplete adoption history")
    ids = [read]
    program = []
    for i, (rule, record) in enumerate(zip(active, records)):
        require(isinstance(rule, list) and len(rule) == 4 and isinstance(record, list) and len(record) == 6,
                "malformed adoption")
        ticket, goal, delta, mode = rule
        ref, epoch, writers, report, decision, adoption = record
        require(ref == ticket and goal == learn.TARGETS[i] and mode in ("Augment", "Replace")
                and learn.legal(delta, goal), "wrong active rule")
        program.extend(delta)
        require(learn.example(program, goal)[0] == "Passed", "invalid learned program")
        require(isinstance(writers, list) and ((len(writers) == 4 and writers[0] == "Trials")
                or (goal == "Attention" and len(writers) == 3 and writers[0] == "Samples")),
                "wrong trial writers")
        # The original epoch is the proposal itself. A Stale reset has its own ID.
        if epoch != ticket:
            ids.append(epoch)
        ids.extend([ticket, *writers[1:], report, decision, adoption])
    require(all(isinstance(i, str) and i for i in ids) and len(set(ids)) == len(ids),
            "missing or repeated writer")
    return active, records


def audit(run, expect, state, records, activate):
    """Compare each independent read with the writers witnessed during both lessons."""
    facts, active, _ = state

    def check(rules, expected):
        result, read = expect("agent", ["Adoptions"], "Adoptions")
        require(recover(result, read, run) == (rules, expected), "wrong adoption history")

    def unchanged(role, signal, before):
        reply, _ = expect(role, signal, "Ignored")
        require(reply["state"] == before, "refusal changed the active program")

    check(active, records)
    refused, _ = expect("runner", ["Adoptions"], "Ignored")
    require(refused == dict(run=run, kind="Ignored", effect=["Quiet"], details=[]),
            "unexpected adoption evidence")
    unchanged("runner", activate, state)
    unchanged("owner", ["Retire", active[0][0]], state)
    check(active, records)
    retired, _ = expect("owner", ["Retire", active[1][0]], "Retired")
    parent = [facts, active[:1], []]
    require(retired["state"] == parent and retired["details"] == [], "wrong parent after retirement")
    unchanged("runner", activate, parent)
    check(active[:1], records[:1])


if __name__ == "__main__":
    from . import evidence
    print(installation("0" * 32, evidence.KEYS), end="")
