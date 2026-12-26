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
import json, os, re, time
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
    """What iterfly said to people in this message: assistant text, and the content of each `send` call.
    iter stores a tool call under message["tool_calls"][i]["function"], with its arguments as a JSON string.
    Other tools (shell, python) are not read: their arguments are commands, not statements to anyone."""
    parts = []
    content = message.get("content")
    if isinstance(content, str):
        parts.append(content)
    elif isinstance(content, list):
        parts += [p["text"] for p in content if isinstance(p, dict) and isinstance(p.get("text"), str)]
    for call in message.get("tool_calls") or []:
        function = call.get("function") or {} if isinstance(call, dict) else {}
        if function.get("name") != "send":
            continue
        try:
            sent = json.loads(function.get("arguments") or "{}").get("content")
        except (ValueError, AttributeError):
            continue
        if isinstance(sent, str):
            parts.append(sent)
    return " ".join(parts)

def _entries(text):
    """Splits ledger or archive text into (lines before the first entry, entries). An entry is the list of
    lines from one "## Entry " heading up to the next."""
    head, entries, current = [], [], None
    for line in text.splitlines(keepends=True):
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
    return head, entries

def _rollover():
    """Move oldest ## Entry blocks out when over budget; header lines always stay."""
    try:
        text = LEDGER.read_text(encoding="utf-8")
    except OSError:
        return text if (text := LEDGER.exists()) else ""
    if len(text) <= BUDGET:
        return text
    head, entries = _entries(text)
    archive = ARCHIVE.read_text(encoding="utf-8") if ARCHIVE.exists() else ""
    if archive and not archive.endswith("\n"):
        # The last write to the archive stopped part-way. End its line, so that the next entry's heading
        # starts a line and the cut-off text stays a separate, visibly incomplete entry.
        with ARCHIVE.open("a", encoding="utf-8") as f:
            f.write("\n")
        archive += "\n"
    archived = {"".join(e) for e in _entries(archive)[1]}
    while entries and sum(len(e) and sum(map(len, e)) for e in entries) + sum(map(len, head)) > BUDGET and len(entries) > 1:
        moved = entries.pop(0)
        block = "".join(moved)
        # Archive first, then shorten the ledger. A stop in between leaves the entry in both files, and the
        # next run finds an equal entry in the archive and does not copy it again. Entries are compared
        # whole, from heading to end: an entry with the same heading and different text, or one that is
        # only the beginning of an archived entry, is a different entry and is archived too.
        if block not in archived:
            with ARCHIVE.open("a", encoding="utf-8") as f:
                f.write(block)
            archived.add(block)
    remainder = "".join(head) + "".join("".join(e) for e in entries)
    if remainder != text:
        # written to a second file and renamed, so that a stop leaves the old ledger or the new one, never half
        temporary = LEDGER.with_name(LEDGER.name + ".tmp")
        temporary.write_text(remainder, encoding="utf-8")
        os.replace(temporary, LEDGER)
    return remainder

def _auto_capture(messages):
    """Flag future-behavior cues in recent iterfly drafts that lack a ledger twin."""
    try:
        ledger = LEDGER.read_text(encoding="utf-8").lower()
    except OSError:
        return
    # an entry that has moved to the archive is still recorded, and must not be captured a second time
    if ARCHIVE.exists():
        ledger += ARCHIVE.read_text(encoding="utf-8").lower()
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
