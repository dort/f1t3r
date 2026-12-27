"""The importance component — first executable form of the owner-approved design.

Approved 2026-12-26 (docs/handoffs/three_open_questions_decisions.md):
§2 of iterfly-via-iter-proposes-importance-component.md revision 3 is
approved as written, and the held notices are the owner's pick from
Codex's candidates. This module carries the component's side only:
intake snapshotting, the propose decision, post-refusal behaviour and
consumption records. The bounds and the grant stay with the bridge
(its own allowance files); the notice texts here are the exact strings
the owner chose — chats never receive anything else while held.

Dependencies: none beyond the stdlib and this package's decision model.
No live bridge or service takes part.
"""
import hashlib
import json


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def sha256(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# --- Owner-approved notice wording (three_open_questions_decisions.md) -------

NOTICE_HELD_FOR_DECISION = "I'm waiting for a decision on an earlier request."
NOTICE_HELD_FOR_TOOL = "I'm waiting for confirmation of an earlier tool call."
NOTICE_SAVED_MESSAGE = "I've saved your message."


def hold_notice(state, *, replied_to_message):
    """The one text a chat receives while iter is held, per the owner's
    decision: decision-hold vs tool-hold; the second sentence is added
    when the reply answers a message that was saved during the hold.
    Returns (chat_text, terminal_only_lines) — the owner's command line
    belongs to the terminal channel and the bridge log, never chats."""
    if state == "held_for_decision":
        base = NOTICE_HELD_FOR_DECISION
    elif state == "held_for_tool":
        base = NOTICE_HELD_FOR_TOOL
    else:
        raise ValueError(f"notice undefined for {state!r}")
    if replied_to_message:
        base += " " + NOTICE_SAVED_MESSAGE
    return base, ("owner command input stays out of chats",)


# --- Intake: identity snapshot with immutable issuance ids --------------------

IDENTITY_FIELDS = {"promise": ("obligation",), "person": ("input_id", "route"),
                   "task": ("revision",)}


class IntakeError(ValueError):
    pass


def intake(entries, obligations):
    """Snapshot every depends entry against its source record at storage
    time. A missing, unknown, resolved or field-incomplete record refuses
    the whole line; the caller then stores an empty depends list and the
    empty-list rule holds (proposal §2, owner-approved)."""
    checked = []
    for entry in entries:
        form, _, _ = str(entry).partition(":")
        if form not in IDENTITY_FIELDS:
            raise IntakeError(f"unknown form {form!r}")
        record = obligations.get(entry)
        if record is None or not record.get("unresolved"):
            raise IntakeError(f"{entry} is unknown, inactive or resolved")
        fields = {}
        for field in IDENTITY_FIELDS[form]:
            if not record.get(field):
                raise IntakeError(f"{form} needs {field} at intake")
            fields[field] = record[field]
        issuance = record.get("issuance_id")
        if not issuance:
            raise IntakeError(f"{entry} has no immutable issuance id")
        checked.append(dict(entry=entry, fields=fields, issuance_id=issuance))
    return checked


def still_outstanding(snapshot, obligations):
    """Code-only check without any model call: same issuance id, same
    identity fields, still unresolved. Any drift makes the dependency
    stale and the hold stands (owner-approved §2 wording)."""
    source = obligations.get(snapshot["entry"])
    if source is None or not source.get("unresolved"):
        return False
    if source.get("issuance_id") != snapshot["issuance_id"]:
        return False
    return all(source.get(field) == value for field, value in snapshot["fields"].items())


# --- Consumption records (codex amendment 3, crash-safe) ---------------------

def consume(snapshots, *, instruction_id, request_id):
    """Bind checked snapshots into the one intended request and save them
    *with* the attempt. Three identities stay distinct (Codex review of
    b675692, reproduced at 90c2a30: two successive lines referring to the
    same still-outstanding promise made cleanup discard BOTH lines and let
    one issuance serve two requests):

    - obligation issuance id: identifies the source commitment;
    - instruction id: identifies this fresh depends line, allocated by the
      loop when the line is written, different for every line even when
      the entries are identical;
    - request id: identifies the intended call.

    The consumption record carries all three, so a consumed line is never
    bound to a second request and a fresh line for the next call always
    survives cleanup. `snapshots` may be one snapshot or a list (two
    entries on one line consume once)."""
    snaps = snapshots if isinstance(snapshots, list) else [snapshots]
    if not snaps:
        raise IntakeError("nothing to consume")
    if not instruction_id:
        raise IntakeError("every depends line carries an instruction id")
    issuances = []
    for s in snaps:
        if not s.get("issuance_id"):
            raise IntakeError("source has no immutable issuance id")
        issuances.append(s["issuance_id"])
    return dict(instruction_id=str(instruction_id), request_id=request_id,
                issuances=issuances)


def already_bound(instruction_id, saved_consumptions):
    """True when the loop itself already consumed this instruction; a
    consumed line is never bound to another call."""
    return any(d["instruction_id"] == str(instruction_id)
               for d in saved_consumptions)


def cleanup(leftover_line, saved_consumptions):
    """Recovery after a stop between writing the line and storing the
    attempt. Only the loop's own consumption decides: a left-over line
    whose instruction id was consumed is discarded; a line with any other
    instruction id is newer and stays — even when its entries name the
    same, still-outstanding obligations as an earlier line."""
    lid = leftover_line.get("instruction") if isinstance(leftover_line, dict) else None
    if not lid:
        raise IntakeError("left-over line carries no instruction id")
    if already_bound(lid, saved_consumptions):
        return "discarded"
    return "kept"
