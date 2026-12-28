"""Three separately funded Attention samples in one runner deploy. No signing or dispatch."""
from pathlib import Path

from . import delivery, evidence, learn, refill, revalidate, trial_collection
from .probe import require


def installation(run, keys):
    term = revalidate.installation(run, keys)
    private = Path(__file__).with_suffix(".rho").read_text()
    for old, new in (
        ("pickTrial, suggestTrial in {",
         "pickTrial, suggestTrial, sampleRequest, checkPairs, runSamples in {"),
        ("    contract inspectBook(", private + "\n    contract inspectBook("),
        ('["runner", ["Trials"]] =>',
         '["owner", ["FundSamples", _, _]] => sampleRequest!(signal, identity, *out)\n'
         '        ["runner", ["Samples", _, _]] => sampleRequest!(signal, identity, *out)\n'
         '        ["runner", ["Trials"]] =>'),
        ('signal.nth(0) == "Fund" or', 'signal.nth(0) == "FundSamples" or signal.nth(0) == "Samples" or '
         'signal.nth(0) == "Fund" or'),
        # Never advise an individual trial while the three modes are reserved or spent.
        ('pickTrial!(["Keep", "Augment", "Replace"], slots, entries, *choice)',
         '''if (record.nth(2).nth(2) == ["Keep", "Augment", "Replace"]) { choice!("Samples") }
                  else {
                    if (record.nth(2).nth(3).contains("Samples")) { choice!([]) }
                    else { pickTrial!(["Keep", "Augment", "Replace"], slots, entries, *choice) }
                  }'''),
        # Never top up a pending or failed batch. A new epoch clears its debit.
        ("and writer == base and", 'and writer == base and not debits.contains("Samples") and'),
        # An ordinary Trial naming the reserved grant must return the book.
        ("runTrial!(snapshot, epoch, ticket, mode, identity, *out)\n                      }",
         "runTrial!(snapshot, epoch, ticket, mode, identity, *out)\n                      }\n"
         '                      _ => { book!(start) | out!("Ignored", []) }'),
    ):
        require(term.count(old) == 1, "unexpected Revalidate collector")
        term = term.replace(old, new)
    return term


def finish(run, submit, snapshot, answer, sources):
    """After three interruptions, check the grant, spend, original writers and every live result."""
    expect = refill.private_receipts(run, submit)
    facts, _, (ticket, _, _) = snapshot
    modes = list(learn.MODES)
    first = refill.fund(expect, ticket, ticket, ["Unit", "Unit"])
    supplement = ["FundSamples", ticket, first]
    refused, _ = expect("runner", supplement, "Ignored")
    require(refused["details"] == [], "runner supplemented its own grant")
    funded, grant = expect("owner", supplement, "Funded")
    require(funded["details"] == [ticket, first, grant, modes], "wrong sample grant")
    before = [snapshot, {}, [ticket, grant, modes, {}]]
    trials, read = expect("runner", ["NextTrial"], "NextTrial")
    require(trials["details"] == [read, before, "Samples"], "wrong sample reservation")
    command = trial_collection.resume(trials, read, run, funded=True, suggested=True, tracked=True, grouped=True)
    require(command == ["Samples", ticket, grant], "worker missed the sample reservation")
    individual, _ = expect("runner", ["Trial", ticket, "Keep", grant], "Ignored")
    require(individual["details"] == [], "spent reserved units on one mode")
    complete, writer = expect("runner", command, "Complete")
    slots = {}
    for mode in modes:
        offer = ["Quiet"] if mode == "Replace" else ["RunTool", facts[2][1], "Attention"]
        slots[mode] = [writer, [answer, offer, delivery.expected(snapshot, mode)]]
    require(complete["details"] == [ticket, "Samples", writer, slots, sources], "wrong live samples or sources")
    late, _ = expect("runner", command, "Ignored")
    require(late["details"] == [], "sample reservation reused")
    book = [snapshot, slots, [ticket, writer, [], {"Samples": [grant, writer]}]]
    trials, read = expect("runner", ["Trials"], "Trials")
    require(trials["details"] == [read, book], "lost sample writers or debit")
    return book, trials, read


if __name__ == "__main__":
    print(installation("0" * 32, evidence.KEYS), end="")
