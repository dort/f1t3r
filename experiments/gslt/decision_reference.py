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


IDENTITY_FIELDS = {"promise": ("obligation",), "person": ("input_id", "route"),
                   "task": ("revision",)}

# Admissible on-chain outcomes for a proposal (Claude's post-Codex revision;
# only unknown or rejected may propose — the recovery paths own the rest).
ADMISSIBLE_OUTCOMES = ("unknown", "rejected")


def bind_depends(entries, *, attempt_id, obligations):
    """§2: check entry forms against durable records, never model judgment.

    Each entry must be one of three checked forms and must still match its
    source record at storage time. Anything unmatched makes the whole record
    refuse; the caller then stores `depends: []` and the empty-list rule holds.

    The snapshot is what matters: intake stores each source's *identifying
    fields* (a promise's outstanding obligation, a person's input id and
    route, a task's revision) — not the entry string. A record whose fields
    later change (the same person writes a new input, a task's revision
    moves) no longer matches, so recovery requires the specific id and
    route (Codex review, 2026-12-26). The bound record is keyed by identity —
    the intended request's id plus the sources' immutable issuance ids — so
    a leftover copy from another request carrying identical text can never
    satisfy this call.
    """
    if not isinstance(entries, list):
        raise IntakeError("not a list")
    checked = []
    for entry in entries:
        form, _, _ = str(entry).partition(":")
        if form not in ("promise", "person", "task"):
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
    identity = sha256(encode([attempt_id, [c["issuance_id"] for c in checked]])).hexdigest()
    return dict(attempt_id=attempt_id, identity=identity, entries=checked,
                depends=checked or [])


def matches(record, obligations):
    """A bound entry still matches its source: same issuance id, same identity
    fields, still unresolved. Any drift (new input from the same person, a
    moved task revision, a changed route) makes it stale."""
    source = obligations.get(record["entry"])
    if source is None or not source.get("unresolved"):
        return False
    if source.get("issuance_id") != record["issuance_id"]:
        return False
    return all(source.get(field) == value for field, value in record["fields"].items())


def consume(snapshots, *, instruction_id=None, attempt_id):
    """Bind source snapshots into one intended call and save them *with* the
    attempt (proposal §2, Codex v2 amendment 3). Since Codex's review of
    b675692 the record also carries the instruction id of the depends line
    (allocated by the loop), so two successive lines naming the same
    still-outstanding promise stay distinguishable from each other; `snapshots`
    may be a single snapshot or a list. Cleanup compares the instruction id
    when both records carry it."""
    snaps = snapshots if isinstance(snapshots, list) else [snapshots]
    if not snaps:
        raise IntakeError("nothing to consume")
    issuances = []
    for s in snaps:
        if not s.get("issuance_id"):
            raise IntakeError("source has no immutable issuance id")
        issuances.append(s["issuance_id"])
    return dict(issuance_id=issuances[0], issuances=issuances,
                instruction_id=str(instruction_id) if instruction_id else None,
                attempt_id=attempt_id)


def cleanup(leftover, saved_consumptions):
    """Recovery after a stop between write and cleanup: discard the leftover
    only when the loop's own saved consumption names the same instruction
    (when both carry one); without an instruction id the comparison falls
    back to the obligation issuance ids. A fresh line always survives."""
    lid = leftover.get("instruction_id") or leftover.get("instruction")
    for done in saved_consumptions:
        did = done.get("instruction_id")
        if lid and did:
            if str(lid) == str(did):
                return "discarded"
        elif lid is None and did is None:
            if set(done["issuances"]) & {leftover["issuance_id"]}:
                return "discarded"
        elif not lid and not did:
            if set(done["issuances"]) & {leftover.get("issuance_id",)}:
                return "discarded"
    return "kept"


def propose(*, attempt, bound, owner_decisions=None, pending_proposals=None,
            obligations=None):
    """The component's part (proposal §4 steps 1-3, 5a): decides only from
    durable inputs it can check. A refusal here leaves no record on chain.

    attempt:      {"request": id, "outcome": "failed"|"interrupted"|..., "settled": bool}
    bound:        output of bind_depends, or None when intake refused or absent
    obligations:  current source records, for the staleness re-check
    """
    owner_decisions = owner_decisions or ()
    pending_proposals = pending_proposals or ()
    # Boundary (Codex review): this function is for verified unresolved model
    # holds only. A settled or answered attempt is never its input.
    if attempt.get("settled") or attempt.get("outcome") in ("answered", "succeeded"):
        return ("no-proposal", "attempt-already-settled")
    # Admissible outcomes sit at the tested boundary before proposal (Claude's
    # post-Codex revision and Codex's review of b675692): only an unknown or
    # rejected on-chain outcome may propose. A missing outcome (still waiting)
    # and an interrupted tool call are not proposals — their recovery paths
    # (c4de685) own the retry, spending the bridge allowance like any repeat.
    if attempt.get("outcome") not in ADMISSIBLE_OUTCOMES:
        return ("no-proposal", f"outcome-not-admissible:{attempt.get('outcome')}")
    # 1. An outstanding owner decision settles first, without a person entry.
    if any(d.get("request") == attempt["request"] for d in owner_decisions):
        return ("settled", "owner-decision-first")
    # 2-3. Depends read: missing, stale, mismatched or empty answers no.
    if bound and bound.get("attempt_id") != attempt["request"]:
        return ("no-proposal", "binding-keyed-to-another-request")
    # The stored identity is re-derived from the sources' issuance ids, so a
    # tampered or stale identity cannot pass (Codex review: changing the
    # top-level identity left the decision unchanged before this check).
    if bound and bound.get("depends"):
        expected = sha256(encode([attempt["request"],
                                  [c["issuance_id"] for c in bound["depends"]]])).hexdigest()
        if bound.get("identity") != expected:
            return ("no-proposal", "identity-does-not-match-sources")
    depends = (bound or {}).get("depends")
    if not depends:
        return ("no-proposal", "empty-or-unmatched-depends")
    for record in depends:
        if not matches(record, obligations or {}):
            return ("no-proposal", "obligation-changed-during-hold")
    # 5a. One proposal per hold; a pending one means hold. The component may
    # recommend; only the bridge can grant a repeat (Codex review).
    if pending_proposals:
        return ("no-proposal", "proposal-already-pending")
    return ("propose", "worth-repeating-with-recorded-dependency")


def grant(*, attempt, bridge, owner_decisions=None):
    """The bridge's read-back (proposal §4 steps 4, 5b): the allowance is the
    bridge's own file, verified atomically at acceptance. A refusal here
    leaves a supersede and a `refused` release record — the difference the
    split shows (Claude review, 2026-12-26).

    bridge: {"released": n, "last_release_has_tool_answer": bool|None,
             "allowance_spent_today": int}
    """
    owner_decisions = owner_decisions or ()
    if any(d.get("request") == attempt["request"] for d in owner_decisions):
        return ("settled", "owner-decision-first")
    if bridge["released"] == 0:
        worth = True      # first eligible release needs no prior tool answer
    else:
        worth = bool(bridge["last_release_has_tool_answer"])
    if not worth:
        return ("refused", "no-fresh-tool-answer-since-last-release")
    if bridge["allowance_spent_today"] >= 5:
        return ("refused", "rolling-24h-bounds")
    return ("granted", "repeat-within-bounds")


def after_refusal(notice_state, incoming_message):
    """Post-refusal behaviour from `dort/if` (Claude review): iter keeps the
    stored attempt, sends the notice, and only the owner's record ends the
    hold. A message that arrives during a hold is saved and gets the notice;
    it never leads to a proposal (e4f1550). Two bridge outcomes the model
    now carries: a supersede for a request the owner already released reads
    back `honoured` with rule `not-held` and is not counted; a failed or
    expired supersede deploy stores no record, iter drops the saved copy,
    and the next proposal is a new one."""
    if notice_state["hold_active"]:
        return ("saved-noticed", "message-during-hold-never-proposes")
    return ("error", "message-after-hold-ended-without-owner-record")


def decide(*, attempt, bound, bridge, owner_decisions=None, pending_proposals=None,
           obligations=None):
    """Convenience wrapper: the component's part, then the bridge's read-back."""
    outcome = propose(attempt=attempt, bound=bound, owner_decisions=owner_decisions,
                      pending_proposals=pending_proposals, obligations=obligations)
    if outcome[0] in ("no-proposal", "settled"):
        return outcome
    return grant(attempt=attempt, bridge=bridge, owner_decisions=owner_decisions)
