"""Interrupt the peer's response between two submissions. No signing or dispatch."""
import json
from pathlib import Path
from textwrap import indent

from . import check_replies, model_body, model_clients, model_reopen
from .probe import require


def pieces(answer, writer):
    """Split an existing winner's command. Never synthesize missing bytes."""
    kind, *refs, action, body = answer
    require(kind == "AnswerModel" and action == ["Wants", "open_tasks"] and len(refs) == 5
            and body in model_body.reports(refs[-1]), "wrong answer")
    return ["BeginBody", *refs, body[:-1]], ["EndBody", *refs, writer, body[-1]]


class Capture(model_reopen.Reopen):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        forms = [json.dumps(body[:-1]).replace('"START_ID"', 'winner')
                 for body in model_body.reports("START_ID")]
        prefix = 'signal == ["BeginBody", n, input, ask, [store.nth(1), recipe], winner, '
        valid = ' or\n                   '.join(prefix + form + ']' for form in forms)
        layer = Path(__file__).with_suffix(".rho").read_text().replace("VALID_PREFIX", valid)

        # Preserve the public reads. Wrap just the mutation branch so both
        # the Note check and saveModel get the same reassembled command.
        route = f'            ["{run}", signal] => {{'
        begin = source.index(route)
        end = source.index('            _ => Nil', begin)
        branch = source[begin:end]
        start = branch.index("                new result in {")
        finish = branch.rindex("              }\n            }")
        dispatch = branch[start:finish]
        report = '                    [_, ["ReportModel", _, _, _, _, _, _]] =>'
        require(dispatch.count(report) == 1, "unexpected report route")
        dispatch = dispatch.replace(report, '''                    [_, []] => decline!(facts, store, job, *result)
                    [_, ["BeginBody", _, _, _, _, _, _]] =>
                      beginBody!(actor, signal, *actual.toString(), facts, store, job, decisions, height, *result)
''' + report)
        branch = (branch[:start].replace(', signal] =>', ', wire] =>') + '''                new joined in {
                  assemble!(actor, wire, height, *joined) |
                  for (@signal <- joined) {
''' + indent(dispatch, "    ") + '''                  }
                }
''' + branch[finish:])
        peek = '''            ["RUN", ["ModelCapture", start]] => {
              for (@actor <- role) {
                if (actor == "runner" or actor == "clientA" or actor == "clientB") {
                  for (@index <<- archive) {
                    new found in {
                      if (index.nth(2).contains(["Prefix", start])) { found!(index.nth(2).get(["Prefix", start])) }
                      else { found!([]) } |
                      for (@prefix <- found) {
                        reply!({"run": "RUN", "kind": "ModelCapture", "effect": ["Quiet"],
                                "details": [*actual.toString(), height, start, prefix]})
                      }
                    }
                  }
                } else {
                  reply!({"run": "RUN", "kind": "Ignored", "effect": ["Quiet"], "details": []})
                }
              }
            }
'''.replace('"RUN"', json.dumps(run))
        source = source[:begin] + peek + branch + source[end:]
        source = source.replace("resolveStep, linkStep,", "beginBody, assemble, resolveStep, linkStep,")
        source = source.replace("  contract entry(", layer + "\n  contract entry(")
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        index = state[4]
        evidence = index[2]
        original = super().transition
        ignored = "Ignored", state, ["Quiet"], []

        def step(command):
            return original(state, actor, command, deploy, run=run, height=height, preferred=preferred)

        match signal:
            case ["ModelCapture", target]:
                if actor not in ("runner", *model_clients.CLIENTS):
                    return ignored
                found = evidence.get(("Prefix", target), []) if isinstance(target, str) else []
                return "ModelCapture", state, ["Quiet"], [deploy, height, target, found]
            case ["BeginBody", _, _, _, _, str(start), prefix]:
                snapshot = original(state, "runner", ["QueryAttempt"], deploy,
                                    run=run, height=height, preferred=preferred)[3][2]
                match snapshot:
                    case ["SharedContext", [[_, _, [client, winner, at], recipe], _,
                          ["AwaitAnswer", n, ["Context", store, ["Question", event, ask], _]]], _, _, _]:
                        key = ("Prefix", start)
                        if (actor == client and height >= at and key not in evidence and
                                signal[:-1] == ["BeginBody", n, event, ask, [store[1], recipe], winner] and
                                prefix in [body[:-1] for body in model_body.reports(start)]):
                            record = [deploy, height, actor, signal]
                            updated = [*index[:2], {**evidence, key: record}, index[3]]
                            return "Captured", [*state[:4], updated, state[5]], ["Quiet"], record
                return ignored
            case ["EndBody", *refs, str(start), writer, str(tail)] if len(refs) == 4:
                match evidence.get(("Prefix", start)):
                    case [ref, at, client, ["BeginBody", *saved, prefix]]:
                        if actor == client and height >= at and writer == ref and saved == [*refs, start]:
                            return step(["AnswerModel", *saved, ["Wants", "open_tasks"], [*prefix, tail]])
                return ignored
            case ["AnswerModel" | "ReportModel", _, _, _, _, str(start), *_] if ("Prefix", start) in evidence:
                if (signal[0] != "ReportModel" or signal[-1] != ["NoReply"]
                        or height < evidence[("Prefix", start)][1]):
                    return ignored
        return step(signal)


if __name__ == "__main__":
    print(Capture("clientA", 1019).install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
