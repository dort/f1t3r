"""Checkpoint the flat GSLT Past at Pause on a separate ModelRecorded installation."""
import json
from pathlib import Path

from . import (check_replies, flat_batch, last_batch, model_flat, model_recorded,
               model_release_race, model_serial)
from .deploy import digest
from .probe import require
from .protocol import check_receipt


class Past(model_recorded.Recorded):
    @staticmethod
    def initial():
        return [*model_recorded.Recorded.initial(), {}]

    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        layer = Path(__file__).with_suffix(".rho").read_text()
        route = last_batch.reader_route(
            run, "PastPage", '["PastPage", target]', "@facts, _, _, _ <<- cell",
            "readPage!(facts.nth(3).nth(1), target, *result)")
        history = f'            ["{run}", ["ModelHistory", target]] =>'
        for old, new in (
            ("confirmations, saveConfirmation,", "confirmations, pages, pastInfo, sealPast, readPage, saveConfirmation,"),
            ("  contract entry(", layer + "\n  contract entry("),
            (history, route + history),
            # Keep the logical row count in each ReleaseHistory summary.
            ("new append in {\n                  append!([target,", """new append, measured in {
                  pastInfo!(past, *measured) |
                  for (@info <- measured) {
                    append!([target,"""),
            ("input, past.length(), offer,", "input, info.nth(1), offer,"),
            ("delivery.nth(5)]) |\n                  for (@row <- append)", """delivery.nth(5)])
                  } |
                  for (@row <- append)"""),
            ("new result, progress, tracked in {", "new result, progress, tracked, sealed in {"),
            ("for (@records <- updated; @trail <- progress; @steps <- tracked) {", """if (kind == "Pause") {
                      sealPast!(after, *actual.toString(), *sealed)
                    } else { sealed!([after, details]) } |
                    for (@records <- updated; @trail <- progress; @steps <- tracked; @saved <- sealed) {"""),
            ("cell!(after, chosen, waiting,", "cell!(saved.nth(0), chosen, waiting,"),
            ('"state": [after, chosen, waiting]', '"state": [saved.nth(0), chosen, waiting]'),
            ('"effect": effect, "details": details}', '"effect": effect, "details": saved.nth(1)}'),
        ):
            require(source.count(old) == 1, f"unexpected recorded controller near {old}")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        """Keep the model's linked rows and a separate immutable page table."""
        *live, pages = state
        if len(signal) == 2 and signal[0] == "PastPage":
            if actor != "runner":
                return "Ignored", state, ["Quiet"], []
            page = []
            match signal[1]:
                case ["Checkpoint", pos, total, str()] if type(pos) is int and type(total) is int:
                    if 0 < pos <= info(live[0][3][1])[0]:
                        if pos not in pages:
                            return None
                        if pages[pos][0] == signal[1]:
                            page = pages[pos]
            return "PastPage", state, ["Quiet"], [deploy, page]
        try:
            result = super().transition(live, actor, signal, deploy, run=run, height=height, preferred=preferred)
        except KeyError:
            # ModelHistory peeks at the archive. An allocated but missing
            # Note (or its sealed send on ModelSends) never answers.
            if actor == "runner" and len(signal) == 2 and signal[0] == "ModelHistory":
                return None
            raise
        if result is None:
            return None
        kind, after, effect, details = result
        if kind == "Pause":
            facts, *rest = after
            position, total = info(facts[3][1])
            cursor = ["Checkpoint", position + 1, total, deploy]
            require(position + 1 not in pages and details == [], "unexpected Pause")
            details = [cursor, facts[3][1]]
            pages = {**pages, position + 1: details}
            after = [[*facts[:3], ["Past", ["Add", cursor, ["Nil"]]], facts[4]], *rest]
        elif kind == "ReleaseHistory":
            # heldBefore wraps the same priorDelivery path. Its Note rows
            # also carry the logical Past length computed by pastInfo.
            view = details[1]
            if view[:1] == ["Held"]:
                view = view[4]
            match view:
                case ["Via", path, _] | ["TooFar", _, _, path]:
                    for row in path:
                        if len(row) == 13:
                            note = live[5][row[0][0]][2]
                            row[6] = info(note[3][3])[1]
        return kind, [*after, pages], effect, details


def info(history):
    rows = flat_batch.encode(history, counters=False)
    if rows and rows[-1][0] == "Checkpoint":
        _, position, total, _ = rows[-1]
        return position, total + len(rows) - 1
    return 0, len(rows)


MODEL = Past(model_release_race.A, model_release_race.MODEL.cutoff)
READS = (*model_release_race.READS, "PastPage")
PATTERNS = ('["ModelHistory", target]', '["ReleaseHistory", "Before", anchor]',
            '["ReleaseHistory", "Continue", minimum, cursor]', '["PastPage", target]')


def fixture(run, keys):
    return model_serial.fixture(run, keys, model_release_race.MODEL, PATTERNS, install=MODEL.install)


def cursor_fields(cursor):
    match cursor:
        case ["Checkpoint", pos, count, str(writer)] if (type(pos) is int and type(count) is int
                                                       and 0 < pos <= count < 2**63 and writer):
            return pos, count, writer
    raise ValueError("invalid Past checkpoint")


def predecessor(cursor, rows):
    """The serial script adds one four-row turn. The first page also holds the seed."""
    pos, count, writer = cursor_fields(cursor)
    match rows:
        case [["Rested"], ["Did", "send.0", _], ["Did", "open_tasks", _], ["User", "query-send"], *tail]:
            pass
        case _:
            raise ValueError("incomplete Past turn")
    if pos == 1:
        require(count == len(rows) and all(isinstance(row, list) and row and row[0] in
                ("Rested", "Did", "User", "Nagged") for row in tail), "invalid initial Past")
        return []
    require(len(tail) == 1, "missing previous checkpoint")
    older, size, prior = cursor_fields(tail[0])
    require(older == pos - 1 and size == count - 4 and writer != prior, "discontinuous Past")
    return tail[0]


def expand(value, pages):
    """Restore only the history fields of the closed script. Never expand a user value."""
    if isinstance(value, dict):
        return {key: expand(item, pages) for key, item in value.items()}
    if not isinstance(value, list):
        return value
    match value:
        case ["Past", rows] | ["Context", _, _, rows]:
            pass
        case ["AskModel", _, rows] if rows[:1] != ["Context"]:
            pass
        case _:
            return [expand(item, pages) for item in value]
    history = []
    while rows and isinstance(rows[-1], list) and rows[-1][:1] == ["Checkpoint"]:
        cursor = rows[-1]
        pos, _, _ = cursor_fields(cursor)
        require(pos in pages, "missing Past page")
        saved, chunk = pages[pos]
        check_receipt({"cursor": saved}, {"cursor": cursor})
        predecessor(cursor, chunk)
        history.extend(rows[:-1])
        rows = chunk
    return [*value[:-1], history + rows]


def restore_pause(receipt, writer, pages):
    """Use only settled Pause receipts to maintain a disposable warm cache."""
    match receipt:
        case {"details": [cursor, rows], "state": [[_, _, _, ["Past", [marker]], _], _, _]}:
            pos, _, author = cursor_fields(cursor)
            require(author == writer and pos == len(pages) + 1, "unexpected Pause writer or position")
            check_receipt({"cursor": marker}, {"cursor": cursor})
            predecessor(cursor, rows)
            pages[pos] = [cursor, rows]
            return dict(receipt, details=[])
    raise ValueError("missing new Past page")


def page_checksum(writer, reply):
    """Detect damage to a retained observation. A checksum does not establish settlement."""
    return digest(json.dumps([writer, reply], sort_keys=True, separators=(",", ":"), allow_nan=False))


def load_pages(run, cursor, reader, read, *, prefix=(), save=None):
    """Follow the frozen cursor through verified replies, then fetch the unread tail."""
    pages, used = {}, {reader}
    require(cursor, "missing Past checkpoint")
    while cursor:
        pos, _, writer = cursor_fields(cursor)
        cached = len(pages) < len(prefix)
        if cached:
            match prefix[len(pages)]:
                case [str(ref), dict() as reply, str(checksum)] if ref:
                    require(checksum == page_checksum(ref, reply), "damaged saved Past read")
                case _:
                    raise ValueError("invalid saved Past read")
        else:
            reply, ref = read(["PastPage", cursor])
        require(writer != ref and writer not in used and ref not in used, "reused Past writer")
        used.update((writer, ref))
        match reply:
            case {"details": [_, [_, list() as rows]]}:
                page = [cursor, rows]
                check_receipt(reply, dict(run=run, kind="PastPage", effect=["Quiet"], details=[ref, page]))
            case _:
                raise ValueError("missing Past page")
        cursor = predecessor(cursor, rows)
        pages[pos] = page
        if not cached and save is not None:
            save([ref, reply, page_checksum(ref, reply)])
    require(len(pages) >= len(prefix), "extra saved Past page")
    return pages


def verified_reader(batch, heights):
    """Keep the execution heights from the verified four-slot replies."""
    def read(signal):
        (reply, writer), = batch([("runner", signal)])
        at = reply.get("height")
        require(type(at) is int and (heights[-1][2] if heights else 0) <= at < MODEL.cutoff,
                "invalid Past read height")
        heights.append([writer, signal[0], at])
        return {k: v for k, v in reply.items() if k != "height"}, writer
    return read


def cold_read(run, batch, heights):
    """Follow the latest verified Note. No seed, cache, earlier verdict or client log."""
    read = verified_reader(batch, heights)
    note, reader = read(["ModelHistory", []])
    match note:
        case {"details": [_, [observed, [], _, _, [_, ["ModelNote", _, _, ["Context", _, _, [_, cursor]],
                                                       _, _, _], _, _]]]}:
            require(type(observed) is int and observed == heights[-1][2], "different Note heights")
        case _:
            raise ValueError("missing checkpointed Note")
    pages = load_pages(run, cursor, reader, read)
    proof = model_flat.recover(receipt=expand(note, pages), run=run, read=reader, target=[])
    return proof, pages


def turns(run, seed, batch):
    # Same 100 commands and reference table as ModelRelease. Project the
    # smaller replies back to full terms before every reference comparison.
    pages = {}
    last = []

    def warm(commands):
        (reply, writer), = batch(commands)
        if reply["kind"] == "Pause":
            reply = restore_pause(reply, writer, pages)
        if pages:
            head = pages[len(pages)][0]
            if "state" in reply:
                check_receipt({"last": reply["state"][0][3][1][-1:]}, {"last": [head]})
            if reply["kind"] == "QueryAttempt":
                check_receipt({"last": reply["details"][2][2][2][3][-1:]}, {"last": [head]})
        restored = expand(reply, pages)
        if reply["kind"] == "QueryAttempt":
            last.append(dict(receipt={k: v for k, v in restored.items() if k != "height"},
                             read=writer, run=run, client=model_release_race.A, records=[]))
        elif reply["kind"] == "ModelStarted":
            last[:] = [last[-1], writer, {k: v for k, v in restored.items() if k != "height"}]
        return [(restored, writer)]

    return model_release_race.exercise(run, seed, warm), pages, last


def exercise(run, seed, batch):
    result, pages, last = turns(run, seed, batch)
    proof, cold = cold_read(run, batch, result["heights"])
    # Only the first seven pages belong to the ninth Note. The eighth
    # Pause is later. Compare the fetched contents with the original writes.
    require(len(cold) == 7 and len(pages) == 8 and proof["position"] == 9, "unexpected history boundary")
    for pos, page in cold.items():
        check_receipt({"page": page}, {"page": pages[pos]})
    before, start, won, after = last
    session = model_flat.live_start(before)
    next(session)
    request = session.send((start, won, after))
    session.close()
    require(proof["key"] == [request["request_id"], start] and proof["request_body"] == request["payload"].hex(),
            "different frozen request after restart")
    return dict(result, pages=len(cold), request_bytes=len(request["payload"]))
