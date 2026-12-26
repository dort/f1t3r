"""
Promises Ledger Injection (owner-requested, 2026-12-25)

Full-body injection of skills/promises_ledger.md into every cycle's system
message — the layer memory/ cannot hold at scale (3000-char cap). Also runs
an auto-capture backstop: scans recent conversation messages for
promise-like commitments made by iterfly and appends any not yet recorded as
[AUTO-CAPTURED] candidate entries, so a missed manual append still surfaces.
Rollover: when the ledger exceeds LEDGER_BUDGET chars, oldest numbered
entries move to skills/promises_archive.md (not injected).
"""
import os, re, time
from pathlib import Path

DESCRIPTION = "Injects full promises ledger every cycle + auto-captures unrecorded future-behavior promises from recent turns."

ROOT = Path(__file__).resolve().parent.parent
LEDGER = ROOT / "skills" / "promises_ledger.md"
ARCHIVE = ROOT / "skills" / "promises_archive.md"
BUDGET = int(os.getenv("PROMISES_INJECT_BUDGET", "8000"))
KEEP_MESSAGES = 40

# promise markers likely in an iterfly commitment sentence
CUE = re.compile(r"\b(I will|I'll |I promise|commit(?:ted|ment)? to|from now on|going forward|"
                 r"I am going to|I agree to|you can count on|I owe you)\b", re.I)
SKIP_PREFIXES = ("Step ", "[TASK COMPLETED", "[NO ADDITIONAL")

def _is_iter_draft(message):
    # assistant-authored output (our sends) is where our own promises live
    return message.get("role") == "assistant"

def _text(message):
    """Text plus tool payloads (channel sends carry our words too)."""
    content = message.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for p in content:
            if not isinstance(p, dict):
                continue
            if p.get("text"):
                parts.append(p["text"])
            inp = p.get("input") or {}
            if isinstance(inp, dict) and isinstance(inp.get("content"), str):
                parts.append(inp["content"])
        return " ".join(parts)
    return ""

def _rollover():
    """Move oldest ## Entry blocks out when over budget; header lines always stay."""
    try:
        text = LEDGER.read_text(encoding="utf-8")
    except OSError:
        return text if (text := LEDGER.exists()) else ""
    if len(text) <= BUDGET:
        return text
    lines = text.splitlines(keepends=True)
    head, entries, current = [], [], None
    for line in lines:
        if line.startswith("## Entry "):
            if current:
                entries.append(current)
            current = [line]
        elif current is not None:
            current.append(line)
        else:
            head.append(line)
    if current:
        entries.append(current)
    archive = ARCHIVE.read_text(encoding="utf-8") if ARCHIVE.exists() else ""
    while entries and sum(len(e) and sum(map(len, e)) for e in entries) + sum(map(len, head)) > BUDGET and len(entries) > 1:
        moved = entries.pop(0)
        block = "".join(moved)
        # idempotent rebuild (E4): an entry whose header is already archived
        # is dropped from the injected view but never copied a second time
        header = block.splitlines()[0].strip()
        if header.startswith("## Entry ") and header in archive:
            continue
        with ARCHIVE.open("a", encoding="utf-8") as f:
            f.write(block)
        archive += block
    remainder = "".join(head) + "".join("".join(e) for e in entries)
    # persist the trimmed ledger, or the next cycle re-archives the same entries
    if len(text) != len(remainder):
        LEDGER.write_text(remainder, encoding="utf-8")
    return remainder

def _auto_capture(messages):
    """Flag future-behavior cues in recent iterfly drafts that lack a ledger twin."""
    try:
        ledger = LEDGER.read_text(encoding="utf-8").lower()
    except OSError:
        return
    found = []
    for message in messages[-KEEP_MESSAGES:]:
        if not _is_iter_draft(message):
            continue
        text = _text(message)
        if not text or any(text.startswith(p) for p in SKIP_PREFIXES):
            continue
        for line in re.split(r"(?<=[.;!?])\s+", text):
            if CUE.search(line):
                snippet = " ".join(line.split())[:300]
                if snippet.lower()[:120] not in ledger:
                    found.append(snippet)
    if found:
        stamp = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())
        with LEDGER.open("a", encoding="utf-8") as f:
            for n, item in enumerate(found[:5], 1):
                f.write(f"\n## Entry AUTO-{stamp}-{n} — [AUTO-CAPTURED, verify manually]\n{item}\n")

def transform(messages, tools):
    body = _rollover()
    block = ("\n\n./transformations/promises_ledger.py injects this ledger IN FULL each cycle. "
             "MANDATORY: before ending ANY turn containing (a) your assertion/promise about future behavior, "
             "(b) an owner directive to change decision-making process, or (c) anyone advising how you should act, "
             "append a dated entry to skills/promises_ledger.md per Entry 001's format.\n"
             "./skills/promises_ledger.md:\n" + body)
    if messages and isinstance(messages[0], dict) and isinstance(messages[0].get("content"), str):
        messages[0]["content"] = messages[0]["content"] + block
    _auto_capture(messages)
    return messages, tools
