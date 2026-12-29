"""One archived, client-reported HTTP body on a separate two-client copy."""
import json

from . import check_replies, model_clients, model_transcript, model_transcript_worker
from .model_transcript import initial
from .probe import require


def pack(start, data):
    """Keep the literal Start between hex fragments so Rholang can check it.

    Each string in a ground command is limited to 192 characters. Neither
    spelling requires parsing arbitrary JSON or admitting an open text field.
    """
    require(isinstance(data, bytes), "need the original bytes")
    prefix, found, rest = data.partition(b"fixture.")
    writer = start.encode("ascii")
    require(found and rest.startswith(writer), "wrong response identity")
    tail = rest[len(writer):]
    return ["HTTP", "200", (prefix + found).hex(), start, tail[:96].hex(), tail[96:].hex()]


def reports(start):
    answer = model_transcript_worker.response(start)
    return [pack(start, json.dumps(answer, separators=style).encode())
            for style in ((", ", ": "), (",", ":"))]


def response_bytes(report):
    """Undo pack on a checked report without reserializing the JSON."""
    _, _, prefix, start, first, last = report
    return bytes.fromhex(prefix) + start.encode("ascii") + bytes.fromhex(first + last)


def install(run, keys, *, preferred):
    source = model_transcript.install(run, keys, preferred=preferred)
    # Compare both entire commands, binding the embedded ID to the claim.
    # The original Note path, program evaluation and role check stay in place.
    signal = ('signal == ["AnswerModel", n, input, ask, store.nth(1),\n'
              '                                                winner, ["Wants", "open_tasks"]]')
    forms = [json.dumps(report).replace('"START_ID"', "winner") for report in reports("START_ID")]
    guard = " or\n                ".join(signal[:-1] + ", " + form + "]" for form in forms)
    for old, new in (
        (signal, "(" + guard + ")"),
        ("contract saveModel(@facts,", "contract saveModel(@body, @facts,"),
        ("saveModel!(facts, store, job,", "saveModel!(signal.nth(7), facts, store, job,"),
        ("record, []]) | out!(decisions)", "record, [], body]) | out!(decisions)"),
        ("[ref, record, delivery] =>", "[ref, record, delivery, body] =>"),
        ("result!([height, record, delivery])", "result!([height, record, delivery, body])"),
        ("_, noted], []] =>", "_, noted], [], body] =>"),
        ('["helper", identity, height]])', '["helper", identity, height], body])'),
    ):
        require(source.count(old) == 1, f"unexpected model transcript near {old}")
        source = source.replace(old, new)
    check_replies.check(source)
    return source


def transition(state, actor, signal, deploy, *, run, height, preferred):
    *live, saved = state
    original = signal
    if signal[:1] == ["AnswerModel"]:
        if (len(signal) != 8 or not isinstance(signal[5], str) or not signal[5].isascii()
                or signal[7] not in reports(signal[5])):
            return "Ignored", state, ["Quiet"], []
        original = signal[:7]
    kind, after, effect, details = model_transcript.transition(
        [*live, saved[:3]], actor, original, deploy, run=run, height=height, preferred=preferred)
    if kind == "Note" and live[2][:1] == ["ModelJob"]:
        after[4].append(signal[7])
    elif saved:
        after[4].append(saved[3])
        if kind == "ModelTranscript" and details[1]:
            details[1].append(saved[3])
    return kind, after, effect, details


if __name__ == "__main__":
    print(install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
