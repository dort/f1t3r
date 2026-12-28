"""Phlo of the Note that completes a batch, with the question index built inside it and with it deferred.

Asked for by Codex on 2026-12-28 (docs/handoffs/claude_and_iterfly_mm2_deferred_batch.md). For each history
length the paired fixture rholang/index_cost.note_pair gives two installations that start at the same pending
Continue with empty recovery fields: "inline" (rholang/paged_batch.rho, which builds the pages in the Note)
and "deferred" (rholang/deferred_batch.rho, which does not). Each is installed on the test shard by a new
owner key and given the one runner command; the script keeps the four readers' views of every deploy and the
receipt. Costs are read afterwards from the observer's block entries by the caller, while the blocks exist.

Usage, from the repository root, with the test shard healthy:
    python3 -B failure_tests/index_cost_host.py DIRECTORY [--if-checkout ../if] [--turns 0 1 10 100]
"""
import argparse
import json
import sys
import time
import uuid
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "failure_tests"))
from activation_race_host import READERS, image  # noqa: E402
from rholang import gslt, gslt_probe, index_cost  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("directory", type=Path)
    parser.add_argument("--if-checkout", type=Path, default=ROOT.parent / "if")
    parser.add_argument("--turns", type=int, nargs="+", default=[0, 1, 10, 100])
    arguments = parser.parse_args()
    directory, checkout = arguments.directory.resolve(), arguments.if_checkout.resolve()
    directory.mkdir(parents=True)
    keys = image(directory, checkout, ["keys"])
    trace = open(directory / "trace.jsonl", "w")
    batch = [0]

    def send(role, term, label):
        batch[0] += 1
        result = image(directory, checkout, ["submit"], json.dumps(
            dict(role=role, term=term, queue=1, send_at=time.time() + 3, batch=batch[0])))
        trace.write(json.dumps({"raw": result, "role": role, "queue": 1, "batch": batch[0], "batch_size": 1,
                                "label": label}) + "\n")
        trace.flush()
        views = result["views"]
        states = {reader: views.get(reader, {}).get("state") for reader in READERS}
        receipts = views["observer"].get("receipts") or [None]
        print(label, result["deploy"][:16], states if set(states.values()) != {"DEPLOY_STATE_FINALIZED"} else "all four finalized",
              (receipts[0] or {}).get("kind"), flush=True)
        return receipts[0], states

    with TemporaryDirectory() as temporary:
        paged = Path(temporary) / "paged"
        gslt_probe.drive(paged, "Replace", protocol="paged-batch")
        for turns in arguments.turns:
            run = uuid.uuid4().hex
            terms, command, expected = index_cost.note_pair(paged, turns, run, keys)
            for name in ("inline", "deferred"):
                installed, _ = send("owner", terms[name], f"turns {turns} {name} install")
                if not installed or installed.get("kind") != "Installed":
                    print(f"turns {turns} {name}: installation gave {installed}", flush=True)
                    continue
                note, states = send("runner", gslt.Call(command).term(run, installed["uri"]), f"turns {turns} {name} Note")
                same = bool(note) and (note.get("kind"), note.get("state"), note.get("effect")) == \
                    (expected["kind"], expected["state"], expected["effect"])
                print(f"turns {turns} {name}: Note as the fixture expects: {same}", flush=True)


if __name__ == "__main__":
    raise SystemExit(main())
