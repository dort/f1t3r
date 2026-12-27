"""Keep one augmented Open observation in the private cell across turns."""
import json
from pathlib import Path

from . import gslt, trial_collection
from .probe import require


def install(run, keys):
    """Extend only the checked collector's live cell and authenticated dispatch."""
    source = trial_collection.install(run, keys, checked=True)
    contracts = Path(__file__).with_suffix(".rho").read_text().replace("RUN_ID", run)
    initial = json.dumps(gslt.initial())
    entry = "    contract entry(@envelope, reply) = {"
    for old, new in (
        (f"cell!({initial}, [], [])", f"cell!({initial}, [], [], [])"),
        ("changeBook in {", "changeBook, restore, request in {"),
        ("@progress <- cell", "@progress, @saved <- cell"),
        ("cell!(after, chosen, waiting)",
         "restore!(after, chosen, waiting, saved, kind, signal, identity, effect, details)"),
        ("route!(actor, signal, *actual.toString()", "request!(actor, signal, *actual.toString()"),
        (entry, contracts + entry),
    ):
        require(source.count(old) == 1, "unexpected TrialCheck cell or route")
        source = source.replace(old, new)
    return source


def recover(reply, observation, run):
    """Recover one historical comparison from a verified read. Never propose a retry."""
    if reply == dict(run=run, kind="Ignored", effect=["Quiet"], details=[]):
        return None
    details = reply.get("details")
    require(isinstance(details, list) and len(details) == 8 and
            reply == dict(run=run, kind="Checked", effect=["Quiet"], details=details),
            "unrelated Open observation")
    ticket, number, act, writer, read_id, prediction, answer, verdict = details
    ids = (ticket, act, writer, read_id)
    require(read_id == observation and all(isinstance(i, str) and i for i in ids) and len(set(ids)) == 4,
            "wrong Open identities")
    require(verdict == ("Equal" if prediction == answer else "Different"), "wrong Open comparison")
    return [ticket, number, act, writer, prediction, answer, verdict]


def read(run, expect, record=None, *, role="agent"):
    """Check the recovered record against the adapter's separate Act and Note evidence."""
    kind = "Ignored" if record is None else "Checked"
    reply, observation = expect(role, ["LastOpen"], kind)
    require(recover(reply, observation, run) == record, "wrong retained Open observation")
    return reply["details"]


if __name__ == "__main__":
    from . import evidence
    print(install("0" * 32, evidence.KEYS), end="")
