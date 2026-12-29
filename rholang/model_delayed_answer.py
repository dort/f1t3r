"""Race the peer's delayed answer with exact owner closure on the two-debit copy."""
from pathlib import Path

from . import (check_replies, model_allowance, model_body, model_clients, model_encoding,
               model_saved_answer, model_unreported)
from .probe import require


class DelayedAnswer(model_saved_answer.SavedAnswer):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        # The closed branch must validate the identical bytes without
        # evaluating the tool. Share the complete installed predicate.
        guard = "actor == client and " + model_encoding.recipe_guard() + ' and (signal == ["AnswerModel",'
        require(source.count(guard) == 1, "missing versioned answer guard")
        start = source.index(guard)
        valid = source[start:source.index(") {", start)]
        require(valid.count('signal == ["AnswerModel",') == 2, "expected both response spellings")
        layer = Path(__file__).with_suffix(".rho").read_text()
        source, layer, closed = self.disposition(source, layer, valid)
        held = '      ["Reported", input, ask, start, _, _, _] => {'
        route = 'resolveStep!(actor, signal, identity, facts, store, job, height, *out)'
        # Only ModelHistory, ModelTranscript and delivery need the
        # projection. The report guard always sees the original slot.
        transcript = '[previous, [ref, record, delivery, [body, _]]] => { if (ref == step)'
        for old, new, count in (
            ("summarize, refusalStep,", "summarize, resolveStep, linkStep, putResolution, resolvedNote, refusalStep,", 1),
            (held, f'''      ["Reported", _, _, _, _, _, ["NoReply"]] => {route}
''' + closed + held, 1),
            ("lookupNote!(index, [], *loaded)", "resolvedNote!(index, [], *loaded)", 2),
            ("lookupNote!(index, target, *loaded)", "resolvedNote!(index, target, *loaded)", 1),
            (transcript, transcript.replace("[body, _]", "[body, _ ...resolution]"), 1),
            ("  contract entry(", layer + "\n  contract entry(", 1),
        ):
            require(source.count(old) == count, f"unexpected saved answer copy near {old}")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def disposition(self, source, layer, valid):
        closed = '''      ["ModelClosed", _, _, []] => resolveStep!(actor, signal, identity, facts, store, job, height, *out)
      ["ModelClosed" ...rest] => decline!(facts, store, job, *out)
'''
        return source, layer.replace("PEER", self.peer).replace("VALID_ANSWER", valid), closed

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        facts, store, job, decisions, index, slots = state
        count, head, evidence, budget = index
        ignored = "Ignored", state, ["Quiet"], []
        original = super().transition

        def step(current):
            return original(current, actor, signal, deploy, run=run, height=height, preferred=preferred)

        if signal[:1] == ["ModelHistory"]:
            kind, after, effect, details = step(state)
            if kind == "ModelHistory" and details[1]:
                record = details[1][-1]
                details[1][-1] = project(record, evidence)
            return kind, after, effect, details

        if head and head[1] in evidence and signal[:1] in (["ModelTranscript"], ["Start"]):
            # Supply the old delivery check with the effective Note. Only
            # its delivery index can change. Never rewrite the actual slot.
            previous, entry = model_allowance.lookup(index, slots, [])
            _, note, _, body = project(entry, evidence)
            if note[0] == "ModelNote":
                view = [head, previous, note, body[:2]]
                kind, after, effect, details = step([*state[:5], {**slots, count: view}])
                return kind, [*after[:5], slots], effect, details

        closed = job[:1] == ["ModelClosed"]
        if closed:
            recall = (actor == "owner" and len(signal) == 4 and signal[0] == "Decide"
                      and isinstance(signal[1], str) and signal[1] in decisions)
            if (recall or signal in (["QueryAttempt"], ["Inspect"], ["Refresh"])
                    or signal[:1] in (["Decision"], ["ModelTranscript"])):
                return step(state)
            if job[3] or signal[:1] != ["AnswerModel"]:
                return ignored
        elif not (job[:1] == ["Reported"] and job[-1] == ["NoReply"]
                  and signal[:1] in (["AnswerModel"], ["SupersedeModel"])):
            return step(state)

        match model_allowance.lookup(index, slots, []):
            case [previous, [ask, ["ModelReport", [[priority, through, [client, winner, _] as claim, recipe],
                                _, ["AwaitAnswer", n, ["Context", active, question, past]]] as attempt,
                                report, lost], [], [["NoReply"], debit]]]:
                event, step_id = question[1:]
            case _:
                return ignored
        pending = ["Reported", event, ask, winner, report, lost, ["NoReply"]]
        prior = [count - 1, previous, evidence, budget]
        expected = ["Superseded", job[2], []] if closed else []
        if (evidence.get(winner, []) != expected or height < lost or ask != step_id
                or client != self.peer or head != [ask, winner]
                or store != active or facts[3:] != [["Past", past], ["Model", n]] or budget != debit
                or count <= 1 or model_unreported.join(
                    self, attempt, prior, model_allowance.lookup(prior, slots, []))[:1] != ["Unreported"]):
            return ignored

        def finish(outcome, kind, live, details):
            updated = [count, head, {**evidence, winner: outcome}, budget]
            return kind, [*live, updated, slots], ["Quiet"], details

        if job == pending:
            if actor == "owner" and signal == ["SupersedeModel", n, event, ask, store[1], winner, report, "owner"]:
                decision = [deploy, height, signal]
                live = [facts, store, ["ModelClosed", pending, decision, []], decisions]
                return finish(["Superseded", decision, []], "Superseded", live, decision)
            if signal[:1] == ["AnswerModel"]:
                active_job = ["ModelJob", question, priority, through, claim, recipe]
                # Replay the ordinary Note against the pre-report history on
                # a private copy. Only the live transition and evidence survive.
                kind, after, _, details = step([facts, store, active_job, decisions, prior, slots])
                if kind == "Note":
                    applied = ["Applied", after[2][1], details[2], height, signal[7]]
                    return finish(applied, kind, after[:4], details)
        elif (closed and job[1] == pending and actor == client and height >= job[2][1]
              and signal[:-1] == ["AnswerModel", n, event, ask, [store[1], recipe], winner, ["Wants", "open_tasks"]]
              and signal[-1] in model_body.reports(winner)):
            late = [deploy, height, actor, signal]
            live = [facts, store, [*job[:3], late], decisions]
            return finish(["Superseded", job[2], late], "LateAnswer", live, late)
        return ignored


def project(entry, evidence):
    match entry:
        case [step, ["ModelReport", [[_, _, [_, start, _], _] as assignment, base,
                    ["AwaitAnswer", _, context]], writer, lost], delivery, [["NoReply"], debit]]:
            if start in evidence:
                outcome = evidence[start]
                match outcome:
                    case ["Applied", offer, prediction, at, body]:
                        note = ["ModelNote", assignment, base, context, offer, prediction, at]
                        return [step, note, delivery, [body, debit, ["Applied", writer, lost, ["NoReply"]]]]
                    case ["Superseded", _, _] | ["Superseded", _, _, _]:
                        return [*entry[:3], [*entry[3], outcome[:3]]]
                return []
    return entry


if __name__ == "__main__":
    print(DelayedAnswer("clientA", 1019).install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
