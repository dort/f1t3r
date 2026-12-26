"""Executable reference of proposal revision 3's §2 intake check and §4 decision order.

This is an offline model for the probe batch Codex named for Iterfly
(stale dependency, reordered send, proposal queued during a hold). It runs no
loop, provider or network; every input is a durable record supplied by the caller.
The point is parity: the parts of the proposal that are currently prose become
code with tests, so review targets behavior rather than wording.
"""
from .task_changes import encode
from hashlib import sha256

HOLD_REPLY = "I'm held — an automatic repeat isn't allowed right now."


class IntakeError(ValueError):
    """The depends record references something the code cannot verify."""


def bind_depends(entries, *, attempt_id, obligations):
    """§2: check entry forms against durable records, never model judgment.

    Each entry must be one of three checked forms and must still match its
    source record at storage time. Anything unmatched makes the whole record
    refuse; the caller then stores `depends: []` and the empty-list rule holds.
    The bound record is keyed by identity — the intended request's id plus the
    entries — so a leftover copy from another request carrying identical text
    can never satisfy this call (Codex v2 amendment 3).
    """
    if not isinstance(entries, list):
        raise IntakeError("not a list")
    identity = sha256(encode([attempt_id, entries])).hexdigest()
    checked = []
    for entry in entries:
        form, _, ref = str(entry).partition(":")
        if form not in ("promise", "person", "task"):
            raise IntakeError(f"unknown form {form!r}")
        record = obligations.get(entry)
        if record is None or not record.get("unresolved"):
            raise IntakeError(f"{entry} is unknown, inactive or resolved")
        if form == "person" and not record.get("route"):
            raise IntakeError("person needs the unanswered input's route")
        checked.append(dict(entry=entry, identity=identity))
    return dict(attempt_id=attempt_id, identity=identity, entries=checked,
                depends=checked or [])


def decide(*, attempt, bound, bridge, owner_decisions=None, pending_proposals=None,
           obligations=None):
    """§4 decision order. Returns (action, reason); action is "repeat" or "hold".

    attempt:      {"request": id, "outcome": "failed"|"interrupted"|..., "settled": bool}
    bound:        output of bind_depends, or None when intake refused or absent
    bridge:       {"released": n, "last_release_has_tool_answer": bool|None,
                   "allowance_spent_today": int}   — the bridge's own files
    pending_proposals: count of undecided automatic proposals for this hold
    """
    owner_decisions = owner_decisions or ()
    pending_proposals = pending_proposals or ()
    # 1. An outstanding owner decision settles first, without a person entry.
    if any(d.get("request") == attempt["request"] for d in owner_decisions):
        return ("settled", "owner-decision-first")
    # 2-3. Depends read: missing, stale, mismatched or empty answers no.
    # A binding keyed to a different request is unusable for this call: its
    # identity does not match the intended call, exactly like a stale line.
    if bound and bound.get("attempt_id") != attempt["request"]:
        return ("hold", "binding-keyed-to-another-request")
    depends = (bound or {}).get("depends")
    if not depends:
        return ("hold", "empty-or-unmatched-depends")
    # A stale obligation: any bound entry that resolved since intake holds the call.
    for record in depends:
        source = (obligations or {}).get(record["entry"])
        if source is None or not source.get("unresolved"):
            return ("hold", "obligation-resolved-during-hold")
    # 4. Worth-deciding is delegated to the bridge's freshness state:
    #    - first eligible release (released == 0): available without a prior tool answer
    #    - later charged releases: need a fresh tool-bearing answer since last release
    if bridge["released"] == 0:
        worth = True
    else:
        worth = bool(bridge["last_release_has_tool_answer"])
    if not worth:
        return ("hold", "no-fresh-tool-answer-since-last-release")
    # 5. Propose once per hold, allowance verified atomically at acceptance.
    if pending_proposals:
        return ("hold", "proposal-already-pending")
    if bridge["allowance_spent_today"] >= 5:
        return ("hold", "rolling-24h-bounds")
    return ("repeat", "worth-repeating-with-recorded-dependency")
