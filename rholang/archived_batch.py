"""Keep the latest MM2 pair outside the frequently rewritten task cell. Offline only."""
from pathlib import Path

from . import last_batch
from .last_batch import lookup
from .probe import require


def initial():
    # The first five fields form the live cell. The sixth is the archive channel.
    return [*last_batch.initial(), []]


def install(run, keys):
    contracts = Path(__file__).with_suffix(".rho").read_text()
    return render(run, keys, contracts, "publishBatch, readArchive")


def render(run, keys, contracts, names):
    source = last_batch.install(run, keys, retain=True)
    for old, new in (
        ("saveBatch, readBatch, published,", f"archive, {names}, saveBatch, readBatch, published,"),
        ("  cell!([", "  archive!([]) |\n  cell!(["),
        ("  contract entry(", contracts + "  contract entry("),
        ("_, @saved <<- cell)", "_, @latest <<- cell & @previous <<- archive)"),
        ("readBatch!(facts, store, job, saved, *result)", "readArchive!(facts, store, job, latest, previous, *result)"),
        ("@decisions, @saved <- cell", "@decisions, @latest <- cell"),
        ("saveBatch!(kind, after, store, job, *actual.toString(), saved, *retained)",
         "publishBatch!(kind, after, store, job, *actual.toString(), latest, *retained)"),
    ):
        require(source.count(old) == 1, "unexpected saved batch route")
        source = source.replace(old, new)
    return source


def transition(state, actor, signal, deploy, *, run):
    *live, latest, record = state
    saved = record
    if signal == ["LastBatch"]:
        match latest, record:
            case [], []:
                pass
            case [writer], ["Complete", _, _, _, _, [ref, _]] if writer == ref:
                pass
            case _:
                saved = ["Incomplete"]
    kind, after, effect, details = last_batch.transition([*live, saved], actor, signal, deploy, run=run, retain=True)
    if kind == "Note" and live[2][:1] == ["NextCall"]:
        latest, record = [deploy], after[4]
    return kind, [*after[:4], latest, record], effect, details


if __name__ == "__main__":
    from .evidence import KEYS
    print(install("0" * 32, KEYS), end="")
