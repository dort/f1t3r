"""Attribute a buffered turn through a local Note or the next model Ask. No dispatch."""
import json
from pathlib import Path
import sys

from . import check_replies, gslt, last_batch, model_clients, model_delivery_status as status
from .probe import require
from .protocol import check_receipt

PATH = ("Buffered", "Recorded", "Ask", "Pause", "Hear", "Ask", "Note")
EVENTS = ("query.1", "query.2", "query-send")


def path(event):
    return PATH[:-1] if event == "query-send" else PATH


class BufferedTurn(status.DeliveryStatus):
    @staticmethod
    def initial():
        return [*status.DeliveryStatus.initial(), []]

    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        layer = Path(__file__).with_suffix(".rho").read_text()
        peek = "@facts, @store, @job, @journal <<- cell & @index <<- archive"
        reader = last_batch.reader_route(
            run, "BufferedTurn", '["BufferedTurn", target]', peek,
            "readBuffered!(facts, store, job, index, target, height, journal.nth(1), *result)")
        reader += last_batch.reader_route(
            run, "BufferedTurn", '["BufferedTurn", target, expected]', peek,
            "readPinned!(facts, store, job, index, target, height, journal.nth(1), expected, *result)")
        # Pair the map with the trail in the existing cell. Delivery Start
        # compares and restores this field opaquely. All decision lookups,
        # recalls and updates still operate on the original map alone.
        head, entry = source.split("  contract entry(")
        route = f'            ["{run}", ["DeliveryStatus", target]] =>'
        for old, new in (
            ("findConfirmation,", "findConfirmation, bufferReply, trackBuffer, readBuffered, readPinned,"),
            ("_ => bufferStep!(", "_ => bufferReply!("),
            ("[], {}) |", "[], [{}, []]) |"),
        ):
            require(head.count(old) == 1, f"unexpected delivery header near {old}")
            head = head.replace(old, new)
        for old, new, count in (
            (route, reader + route, 1),
            ("decisions, index, target, height, *result", "decisions.nth(0), index, target, height, *result", 1),
            ("decisions, index, height, *result", "decisions.nth(0), index, height, *result", 1),
            ("decisions, height, *result", "decisions.nth(0), height, *result", 1),
            ("decisions, waiting, details", "decisions.nth(0), waiting, details", 1),
            ("decisions.contains(", "decisions.nth(0).contains(", 2),
            ("decisions.get(", "decisions.nth(0).get(", 3),
            ("updated!(decisions.set(", "updated!(decisions.nth(0).set(", 1),
            ("updated!(decisions)", "updated!(decisions.nth(0))", 1),
            ("new result in {\n                  match [actor, signal]",
             "new result, progress in {\n                  match [actor, signal]", 1),
            ("""for (@records <- updated) {
                      cell!(after, chosen, waiting, records)""",
             """trackBuffer!(decisions.nth(1), kind, *actual.toString(), height, details, *progress) |
                    for (@records <- updated; @trail <- progress) {
                      cell!(after, chosen, waiting, [records, trail])""", 1),
        ):
            require(entry.count(old) == count, f"unexpected delivery route near {old}")
            entry = entry.replace(old, new)
        source = head + layer + "\n  contract entry(" + entry
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        """The linked reference keeps the extra observation outside the original state."""
        *original, trail = state
        match signal:
            case ["BufferedTurn", target] | ["BufferedTurn", target, _]:
                if actor != "runner":
                    return "Ignored", state, ["Quiet"], []
                if len(signal) == 3 and (not trail or signal[2] != trail[0][1]):
                    result = ["Displaced", target, signal[2], trail[0][1]] if trail else []
                    return "BufferedTurn", state, ["Quiet"], [deploy, result]
                view = status.snapshot(original, run, target, height)
                if view is None:
                    return None
                record = []
                if view and trail:
                    saved, rows, _ = trail
                    phase = view[-1]
                    if ((len(rows) == 1 and phase[:1] == ["Held"] and phase[2] == saved[0])
                            or (len(rows) >= 2 and phase[:1] == ["OwnerConfirmed"]
                                and phase[2:] == [saved[0], rows[1][1]])):
                        record = [view, trail]
                return "BufferedTurn", state, ["Quiet"], [deploy, record]
        facts, store, job, *rest = original
        match actor, signal, job:
            case "agent", ["Buffer", ref, "query-send"], ["Held", _, _, hold] if ref == hold and store[3]:
                saved = [hold, deploy, "query-send"]
                result = "Buffered", [facts, store, ["Buffered", saved, job], *rest], ["Quiet"], saved
            case "agent", ["Resume", saved], ["Buffered", [_, source, "query-send"], []] if saved == job[1]:
                if facts[1] != ["Turn", ["Rest"]] or facts[4] != ["Ready"]:
                    return "Ignored", state, ["Quiet"], []
                kind, after, effect, details = gslt.reduce(actor, facts, ["Event", "query-send"])
                if kind != "Hear":
                    return "Ignored", state, ["Quiet"], []
                result = kind, [after, store, ["Request", source], *rest], effect, details
            case _:
                result = super().transition(original, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if result is None:
            return None
        kind, after, effect, details = result
        row = [kind, deploy, height]
        if kind == "Buffered":
            trail = [details, [row], []] if details[2] in EVENTS else []
        elif trail and original[:3] != after[:3]:
            saved, rows, _ = trail
            if len(rows) < len(path(saved[2])):
                trail = ([saved, [*rows, row], details if kind == "Note" else []]
                         if kind == PATH[len(rows)] else [])
        return kind, [*after, trail], effect, details


def recover(result, run, uri, read, target, buffer, inclusions, *, destination=None, outage=None, pinned=False):
    """Bind each successful transition to its finalized submission, even without its receipt."""
    evidence, _ = verify(result, run, uri, read, target, buffer, inclusions, destination, pinned)
    if outage is not None:
        evidence["timing"] = timing(outage, inclusions, [row[1] for row in evidence["steps"]])
    return evidence


def verify(result, run, uri, read, target, buffer, inclusions, destination, pinned, *,
           confirmation=None, other_writers=(), after_pause=False):
    """Retain the checked original context for comparison with a later model question."""
    require(type(pinned) is bool and isinstance(buffer, str) and buffer, "missing Buffer writer")
    expected = [buffer] if pinned else []
    receipt = status.observation(result, run, uri, read, target, "BufferedTurn", *expected)
    match receipt:
        case {"details": [ref, ["Displaced", query, requested, str(current)]]}:
            require(pinned and ref == read and requested == buffer and current and current != buffer
                    and receipt == dict(run=run, kind="BufferedTurn", effect=["Quiet"], details=receipt["details"]),
                    "invalid displacement")
            check_receipt({"target": query}, {"target": target})
            raise ValueError("buffer writer displaced")
        case {"details": [ref, [[observed, _, _, _, [_, ["ModelNote", _, _, _, offer, shadow, _],
                              ["helper", _, started], _], phase] as view,
                              [[hold, writer, event] as saved, rows, outcome]]]}:
            require(receipt == dict(run=run, kind="BufferedTurn", effect=["Quiet"], details=receipt["details"])
                    and ref == read and writer == buffer and event in EVENTS,
                    "wrong buffered question")
        case _:
            raise ValueError("no buffered turn established")
    require(isinstance(rows, list) and 1 <= len(rows) <= len(path(event)), "invalid turn length")
    require(type(observed) is int and type(started) is int, "invalid observation height")
    previous = started
    ids = []
    for expected, row in zip(PATH, rows):
        match row:
            case [kind, str(identity), int(at)] if type(at) is int:
                require(kind == expected and identity and previous <= at <= observed, "invalid turn sequence")
                previous = at
                ids.append(identity)
            case _:
                raise ValueError("invalid turn writer")
    expected_phase = "Held" if len(ids) == 1 else "OwnerConfirmed"
    require(ids[0] == writer and isinstance(phase, list) and phase[:1] == [expected_phase]
            and phase[2:] == [hold, *ids[1:2]], "wrong confirmation or input")
    match offer:
        case [_, _, _, _, ["Number", int(n)], repair, _, value] if type(n) is int:
            pass
        case _:
            raise ValueError("invalid question number")
    # Confirm already belongs to the original delivery check. The first
    # Step continues that turn. Only the next Step asks about the saved input.
    commands = [("agent", ["Buffer", hold, event]), ("agent", ["Step"]),
                ("helper", ["Answer", ["Number", n + 1], ["Rests"]]),
                ("agent", ["Resume", saved]), ("agent", ["Step"]),
                ("helper", ["Answer", ["Number", n + 2], ["Wants", "open_tasks"]])]
    extra = [(identity, role, signal) for identity, (role, signal) in zip(ids[:1] + ids[2:], commands)]
    require(isinstance(inclusions, dict), "need the original submissions")
    delivery = dict(receipt, kind="DeliveryStatus", details=[read, view])
    proof = status.check_status(delivery, run, uri, read, target, destination, inclusions,
                                additional=extra, other_writers=other_writers)
    # No change to the active tool or its rows is possible on this path.
    expected = [repair, value, shadow] if len(rows) == len(PATH) else []
    # On the Following copy only, the paired delivery read supplies the
    # exact confirmation. The caller still has to check the Step's term.
    pause = []
    if after_pause:
        match outcome:
            case ["Ask", _, _, _, _, at, ["Pause", str(writer), when] as pause] if writer:
                require(type(at) is type(when) is int and at <= when <= observed, "inconsistent Pause height")
                outcome = outcome[:-1]
            case _:
                raise ValueError("missing Pause after the following Ask")
    if event == "query-send" and len(rows) == 6 and confirmation is not None and outcome != []:
        match outcome:
            case ["Ask", _, _, _, str(follow), at] if follow and type(at) is int:
                require(previous <= at <= observed, "inconsistent following Ask height")
                expected = ["Ask", *confirmation, follow, at]
            case _:
                raise ValueError("invalid following Ask")
    check_receipt({"result": outcome}, {"result": expected})
    evidence = dict(delivery=proof, saved=saved, steps=rows, result=outcome)
    if after_pause:
        evidence["pause"] = pause
    return evidence, view


def timing(outage, inclusions, ids):
    """Compare trusted host observations on one clock. Heights are not timestamps."""
    match outage:
        case {"stopped": stop, "restored": back, "observations": dict() as seen}:
            require(type(stop) is type(back) is int and 0 <= stop < back and set(seen) == set(ids),
                    "incomplete helper interval")
        case _:
            raise ValueError("missing helper interval")
    windows = []
    earliest = 0
    for writer in ids:
        match seen[writer]:
            case [block, begin, end]:
                require(block == inclusions[writer]["views"]["observer"]["block"]
                        and type(begin) is type(end) is int and 0 <= begin <= end and earliest <= end,
                        "unrelated or inconsistent observation")
                # The transitions are causally ordered even if the host
                # receives verdicts out of order. Their intervals may overlap.
                earliest = max(earliest, begin)
                if stop < begin and end < back:
                    windows.append("During")
                elif begin >= back:
                    windows.append("After")
                elif end <= stop:
                    windows.append("Before")
                else:
                    windows.append("Uncertain")
            case _:
                raise ValueError("missing observation times")
    return windows


if __name__ == "__main__":
    if sys.argv[1:] == ["--render"]:
        print(BufferedTurn("clientA", 1019).install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
    else:
        print(json.dumps(recover(**json.load(sys.stdin))))
