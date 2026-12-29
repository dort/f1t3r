"""Keep the last repaired question and the two distinct claims on a two-client copy."""
from pathlib import Path

from . import check_replies, last_batch, model_clients, pending_query
from .probe import require


def initial():
    return [*model_clients.initial(), []]


def install(run, keys, *, preferred):
    source = model_clients.install(run, keys, preferred=preferred)
    layer = Path(__file__).with_suffix(".rho").read_text()
    reader = last_batch.reader_route(
        run, "ModelTranscript", '["ModelTranscript", step]', "@saved <<- archive",
        """match saved {
                        [ref, record, delivery] => {
                          if (ref == step) { result!([height, record, delivery]) } else { result!([]) }
                        }
                        _ => result!([])
                      }""")
    route = f'            ["{run}", ["QueryAttempt"]] =>'
    decision = '                    ["owner", ["Decide", ticket, _, _]] =>'
    for old, new in (
        ("queryAttempt, govern,", "queryAttempt, archive, saveModel, startDelivery, govern,"),
        ("  cell!([", "  archive!([]) |\n  cell!(["),
        ("  contract entry(", layer + "  contract entry("),
        (route, reader + route),
        (decision, """                    ["helper", ["Start", _]] =>
                      startDelivery!(signal, *actual.toString(), facts, store, job, height, *result)
""" + decision),
        ("} else { updated!(decisions) } |", """} else {
                      match [kind, job] {
                        ["Note", ["ModelJob", ["Question", _, _], _, _, _]] =>
                          saveModel!(facts, store, job, decisions, waiting, details,
                                     *actual.toString(), height, *updated)
                        _ => updated!(decisions)
                      }
                    } |"""),
    ):
        require(source.count(old) == 1, "unexpected two-client installation")
        source = source.replace(old, new)
    check_replies.check(source)
    return source


def note(live, waiting, details, deploy, height):
    facts, store, (_, question, priority, through, claim), decisions = live
    attempt = pending_query.read([facts, store, question, decisions])
    match attempt, waiting, details:
        case ([base, ["AwaitAnswer", n, context]], ["Offered", offer],
              [writer, value, prediction, start, signer]):
            expected = ["send.0", "fixture", *question[1:], n, store[1], deploy, value]
            if writer == store[1] and offer == expected and claim[:2] == [signer, start]:
                return ["ModelNote", [priority, through, claim], base, context, offer, prediction, height]
    return ["Incomplete"]


def transition(state, actor, signal, deploy, *, run, height, preferred):
    *live, saved = state
    if len(signal) == 2 and signal[0] == "ModelTranscript":
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        record = [height, *saved[1:]] if len(saved) == 3 and saved[0] == signal[1] else []
        return "ModelTranscript", state, ["Quiet"], [deploy, record]

    kind, after, effect, details = model_clients.transition(
        live, actor, signal, deploy, run=run, height=height, preferred=preferred)
    facts, store, job, _ = live
    if kind == "Note" and job[:1] == ["ModelJob"]:
        saved = [job[1][2], note(live, after[2], details, deploy, height), []]
    elif kind == "Started" and store[3]:
        match saved:
            case [step, ["ModelNote", _, _, ["Context", original, _, past],
                         ["send.0", "fixture", _, ask, _, _, _, value] as offer, _, at] as record, []]:
                noted = ["Past", ["Add", ["Did", "open_tasks", value], past]]
                if (job == ["Offered", offer] and step == ask and original == store
                        and facts[3] == noted and at <= height):
                    saved = [step, record, [actor, deploy, height]]
                else:
                    return "Ignored", state, ["Quiet"], []
            case _:
                return "Ignored", state, ["Quiet"], []
    return kind, [*after, saved], effect, details


if __name__ == "__main__":
    print(install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
