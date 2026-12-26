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

    # 6. STORED TOOL-CALL FORMAT (Claude finding, 2026-12-26 00:26): iter stores an
    #    assistant message with content=None and the call under
    #    tool_calls[].function.arguments as a JSON string. A send payload in that
    #    shape must be captured exactly like assistant text. Before the repair
    #    (commit context of 29cc683) this failed; without _text reading the
    #    stored shape it fails again.
    import json as _json
    sentence_s = "I will finish the fixture before the next pull."
    stored = [{"role": "system", "content": "BASE SYSTEM PROMPT"},
              {"role": "user", "content": "hello"},
              {"role": "assistant", "content": None,
               "tool_calls": [{"id": "call-fixture-1", "type": "function",
                               "function": {"name": "send", "arguments": _json.dumps(
                                   {"channel": "telegram", "content": sentence_s})}}]}]
    _, _, ledger_s = run_case(stored)
    check("auto-capture: send payload in iter's stored tool-call format is captured",
          "[AUTO-CAPTURED" in ledger_s and sentence_s in ledger_s)

    # 5. MULTI-CYCLE REGRESSION (Codex probe): repeated cycles over budget must
    #    not re-archive the same oldest entry forever. Simulates n cycles by
    #    re-running the transform on the persisted state.
    tmp = Path(tempfile.mkdtemp())
    try:
        m = load()
        ledger = tmp / "ledger.md"
        shutil.copy(HERE / "fixture_ledger.md", ledger)
        m.LEDGER = ledger
        m.ARCHIVE = tmp / "archive.md"
        m.BUDGET = 150  # small: force many entries out, repeatedly
        for _ in range(5):
            m.transform([{"role": "system", "content": "BASE SYSTEM PROMPT"},
                         {"role": "user", "content": "hello"}], [])
        arc = m.ARCHIVE.read_text(encoding="utf-8") if m.ARCHIVE.exists() else ""
        dupes = [ln for ln in arc.splitlines() if ln.startswith("## Entry ")
                 and arc.count(ln) > 1]
        distinct_archived = len({ln for ln in arc.splitlines()
                                 if ln.startswith("## Entry ")})
        # two failure modes of a non-persisting implementation:
        #  (a) the same oldest entry archived repeatedly -> duplicates;
        #  (b) the same oldest entry shadowing the queue forever, so later
        #      entries never reach the archive and the live ledger never
        #      shrinks -> rollover stalls. Both must fail this check.
        stalled = len(ledger.read_text(encoding="utf-8")) \
            >= len((HERE / "fixture_ledger.md").read_text(encoding="utf-8"))
        check("multi-cycle: no duplicate archives AND rollover keeps progressing",
              not dupes and not stalled,
              f"duplicates={dupes[:3]}, distinct_archived={distinct_archived}")
    finally:
        shutil.rmtree(tmp)

    # 8. WHOLE-ENTRY COMPARISON (Codex finding, 2026-12-26): an entry is already
    #    archived only if the archive holds an entry equal to it from heading to
    #    end. An archived entry that begins with the same lines and continues is a
    #    different entry. An archive whose last write stopped part-way ends
    #    without a newline; the next entry must still start on its own line.
    short = "## Entry 1\nThe rule is retained.\n"
    other = "## Entry 2\nKeep this resident.\n"
    for label, prior, expected in (
            ("equal entry is not archived twice", short, short),
            ("entry that is the start of a longer archived entry is archived",
             short + "Except on restart.\n", short + "Except on restart.\n" + short),
            ("entry follows an interrupted archive write on its own line",
             "## Entry 1\nThe rule is ret", "## Entry 1\nThe rule is ret\n" + short)):
        tmp = Path(tempfile.mkdtemp())
        try:
            m = load()
            m.LEDGER, m.ARCHIVE, m.BUDGET = tmp / "ledger.md", tmp / "archive.md", len(other)
            m.ARCHIVE.write_text(prior, encoding="utf-8")
            m.LEDGER.write_text(short + other, encoding="utf-8")
            m._rollover()
            check("archive boundaries: " + label,
                  m.ARCHIVE.read_text(encoding="utf-8") == expected
                  and m.LEDGER.read_text(encoding="utf-8") == other)
        finally:
            shutil.rmtree(tmp)

    print("\nRESULT:", "all checks passed" if not failures else f"FAILURES: {failures}")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
