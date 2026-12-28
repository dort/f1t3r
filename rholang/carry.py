"""Keep fixed Attention histories across a live turn. No signing or dispatch."""
from pathlib import Path

from . import activation_race as race, evidence, refill, trial_collection
from .deploy import digest
from .probe import require


def extend(collector):
    """Specialize the funded collector, leaving the original Refill term available for replay."""
    before, start, rest = collector.partition("    // A separate peek could miss a competing writer.")
    _, end, after = rest.partition("    // Separate observation for a replacement.")
    require(start and end, "unexpected Refill collector")
    collector = before + Path(__file__).with_suffix(".rho").read_text() + "\n" + end + after
    for old, new in (
        ("linkedTrial, fund in {",
         "linkedTrial, fund, archive, lookupScripts, savePairs, remember, tryScripts, runTrial in {\n"
         "    archive!([]) |"),
        ("""new computed in {
                          linkedTrial!(snapshot, mode, *computed) |
                          for (@result <- computed) {
                            recordTrial!(snapshot, epoch, ticket, mode, identity, result, *out)
                          }
                        }""", "runTrial!(snapshot, epoch, ticket, mode, identity, *out)"),
        ('["runner", ["Trials"]] =>', '["agent", ["Scripts"]] => for (@saved <<- archive) {'
         ' out!("Scripts", [identity, saved]) }\n        ["runner", ["Trials"]] =>'),
        ('signal.nth(0) == "Fund")', 'signal.nth(0) == "Fund" or signal.nth(0) == "Scripts")'),
        # A Stale activation reopens the same proposal and can even
        # restore the same snapshot. Bind the signed Report to this book.
        ("match record {\n              [snapshot, slots, _] => {\n                if (snapshot ==",
         "match [record, args] {\n"
         "              [[snapshot, slots, [epoch, _, _]], [submitted, body, base]] => {\n"
         "                if (base == epoch and snapshot =="),
        ("                  govern!(actor, signal, identity, facts, active, progress, *out)",
         '                  govern!(actor, ["Report", submitted, body], identity, facts, active, progress, *out)'),
    ):
        require(collector.count(old) == 1, "unexpected funded route")
        collector = collector.replace(old, new)
    return collector


def installation(run, keys):
    collector = trial_collection.install(run, keys, search=True, linked=True, pruned=True, refill=True)
    return extend(collector)


def replay_installation(term, recorded_hash):
    """Also recognize the exact Carry term queued before the tryScripts fallback."""
    if digest(term) == recorded_hash:
        return term
    before, start, rest = term.partition("    contract tryScripts(")
    _, end, after = rest.partition("    // Preserve Refill's final slot")
    require(start and end, "unexpected Carry collector")
    original = Path(__file__).with_name("replay") / "carry_83fc27a.rho"
    previous = before + original.read_text() + "\n" + end + after
    require(digest(previous) == recorded_hash, "unknown signed term for Carry installation")
    return previous


def scripts(expect, expected):
    response, read = expect("agent", ["Scripts"], "Scripts")
    require(response["details"] == [read, expected] and "state" not in response,
            "wrong saved scripts or writers")
    return response, read


def resume_after_count(run, issue, expect, ledger, before, pairs, number):
    """Audit the removed book, then give a new worker only the saved scripts."""
    (facts, active, (old, _, delta)), slots, _ = before

    def turn(role, signal):
        response, deploy = issue(role, signal)
        if signal[0] == "Event":
            require(response["details"] == ["Cleared", before], "wrong book at interruption")
            response = dict(response, details=[])
        return response, deploy

    after, result = race.checked_turn(turn, ledger, "count", number, [facts, active, []])
    require(result["invoked"] and result["result"] == ["Count", "3"], "lost live count")
    trial_collection.require_empty(refill.private_receipts(run, expect), "old trials survived Hear")
    pairs = pairs.copy()
    for mode, (writer, value) in slots.items():
        pairs.setdefault(mode, [old, writer, value[2]])
    saved, read = scripts(expect, [active, delta, pairs])
    proposal = trial_collection.worker_request(dict(receipt=saved, read=read, run=run))
    require(proposal == ["Propose", active[0][0], "Attention", delta], "wrong reconstructed proposal")
    reviewed, ticket = expect("agent", proposal, "Reviewed")
    current = [after[0], active, [ticket, "Attention", delta]]
    require(reviewed["state"] == current and ticket != old, "proposal still names the old review")
    return current, pairs


def interrupt(run, issue, expect, ledger, snapshot):
    """At the same empty balance as Refill read 71, accept one live count turn."""
    old = snapshot[2][0]
    before = refill.bounded_trials(run, expect, snapshot, ledger.answer("Attention"), stop=True)
    current, pairs = resume_after_count(run, issue, expect, ledger, before, {}, "interrupted")
    ticket = current[2][0]
    fresh, read = expect("runner", ["Trials"], "Trials")
    require(fresh["details"] == [read, [current, {}, [ticket, ticket, []]]],
            "inherited live slots or allowance")
    require(trial_collection.resume(fresh, read, run, funded=True) == ["Wait", ticket, "Keep", ticket],
            "worker skipped the new live sample")
    late = expect("runner", ["Trial", old, "Replace", before[2][1]], "Ignored")
    trial_collection.ignored(late, old, "Replace", ["Other", ticket], "late trial admitted", checked=True)
    return current, {mode: ["Reused", origin, writer] for mode, (origin, writer, _) in pairs.items()}


if __name__ == "__main__":
    print(installation("0" * 32, evidence.KEYS), end="")
