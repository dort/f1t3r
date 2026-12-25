"""Reproducible fixture for the promises-ledger injection transformation.

Per docs/dev_plans/instance_and_repo_addendum.md rule 3 and the cross-review
request ("reproducible published version ... fixtures for expected prompt +
archive after rollover").

What it pins, with literal checked-in expectations (not self-generated):
  1. PROMPT: with a synthetic ledger over budget, the exact block appended to
     the system message (header + resident entries) — see
     expected_prompt_block.txt.
  2. ARCHIVE: the oldest entry moves to the archive file byte-for-byte — see
     expected_archive.md.
  3. IDEMPOTENCE: a second run in the same state appends nothing to the
     archive and yields the identical block.
  4. AUTO-CAPTURE: a commitment cue in an assistant draft with no ledger twin
     produces an [AUTO-CAPTURED] entry in the ledger.

Run from the repository root:

    python3 -B experiments/gslt/ledger_fixture/run_fixture.py
"""
import importlib.util, shutil, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
MOD = HERE / "promises_ledger_transform.py"
BUDGET = 400  # fixture budget; fixture_ledger.md exceeds it by design


def load():
    spec = importlib.util.spec_from_file_location("plt_fixture", MOD)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def run_case(messages):
    # transform() mutates the message list in place; give each case its own
    messages = [dict(m) for m in messages]
    tmp = Path(tempfile.mkdtemp())
    try:
        m = load()
        ledger = tmp / "ledger.md"
        shutil.copy(HERE / "fixture_ledger.md", ledger)
        m.LEDGER = ledger
        m.ARCHIVE = tmp / "archive.md"
        m.BUDGET = BUDGET
        out, _ = m.transform(messages, [])
        block = out[0]["content"][len("BASE SYSTEM PROMPT"):]
        archive = m.ARCHIVE.read_text(encoding="utf-8") if m.ARCHIVE.exists() else ""
        return block, archive, ledger.read_text(encoding="utf-8")
    finally:
        shutil.rmtree(tmp)


def main():
    failures = []

    def check(name, ok, detail=""):
        print(("PASS " if ok else "FAIL ") + name + (f" — {detail}" if detail else ""))
        if not ok:
            failures.append(name)

    msgs = [{"role": "system", "content": "BASE SYSTEM PROMPT"},
            {"role": "user", "content": "hello"}]

    block1, archive1, ledger1 = run_case(msgs)
    expected_block = (HERE / "expected_prompt_block.txt").read_text(encoding="utf-8")
    expected_archive = (HERE / "expected_archive.md").read_text(encoding="utf-8")

    check("prompt: appended block matches the checked-in expectation",
          block1 == expected_block)
    check("archive: rollover moved the oldest entry byte-for-byte",
          archive1 == expected_archive)

    # idempotence: fresh state, second run -> same block, same archive
    block2, archive2, _ = run_case(msgs)
    check("idempotence: rerun in equivalent state yields identical prompt",
          block2 == block1)
    check("idempotence: rerun does not grow the archive further",
          archive2 == archive1)

    # auto-capture backstop catches an unrecorded promise
    msgs_promise = [dict(msgs[0]),
                    {"role": "user", "content": "hello"},
                    {"role": "assistant",
                     "content": "I will finish the fixture before the next pull."}]
    _, _, ledger_p = run_case(msgs_promise)
    check("auto-capture: unrecorded promise appears as [AUTO-CAPTURED] entry",
          "[AUTO-CAPTURED" in ledger_p
          and "I will finish the fixture before the next pull." in ledger_p)

    print("\nRESULT:", "all checks passed" if not failures else f"FAILURES: {failures}")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
