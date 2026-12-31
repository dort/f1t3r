"""Race a fresh saved answer with NoReply. A late copy is evidence only."""
import json
from pathlib import Path
import sys

from . import (check_replies, model_allowance, model_body, model_claim, model_clients, model_delivery_status,
               model_encoding, model_fresh_claim, model_fresh_reply)
from .probe import require


class FreshOutcome(model_fresh_claim.FreshClaim):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        valid = model_encoding.answer_guard(source)
        layer = Path(__file__).with_suffix(".rho").read_text().replace("VALID_ANSWER", valid)
        held = '      ["Reported", input, ask, start, _, _, _] => {'
        for old, new in (
            ("readClaim, readFresh,", "readClaim, readFresh, readOutcome, resolveStep,"),
            ("  contract entry(", layer + "\n  contract entry("),
            ("outcome!(facts)", "outcome!(facts, [[client, through, recipe], []])"),
            ('facts.nth(2), facts.nth(3), ["Ready"]])', 'facts.nth(2), facts.nth(3), ["Ready"]], [])'),
            ("for (_ <- saved; @after <- outcome)", "for (_ <- saved; @after, @extra <- outcome)"),
            ('["Reported", input, ask, start, identity, height, observation],',
             '(["Reported", input, ask, start, identity, height, observation] ++ extra),'),
            # Preserve the original QueryAttempt interface for either client.
            ('      ["ModelJob", question, "',
             '''      ["Reported", input, ask, start, writer, at, ["NoReply"], _, _] =>
        out!(["Reported", input, ask, start, writer, at, ["NoReply"]])
      ["ModelJob", question, "'''),
            (held, '''      ["Reported", _, _, _, _, _, ["NoReply"], _, _] =>
        resolveStep!(actor, signal, identity, facts, store, job, height, *out)
''' + held),
            ("readClaim!(facts, store, job, decisions.nth(0), index, target, height, *result)",
             "readOutcome!(facts, store, job, decisions.nth(0), index, target, height, *result)"),
        ):
            require(source.count(old) == 1, f"unexpected fresh claim copy near {old}")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        facts, store, job, _, index, _, _ = state
        match job:
            case ["Reported", event, step, start, writer, lost, ["NoReply"], [client, through, recipe], late]:
                if signal[:1] == ["AnswerModel"]:
                    expected = "Spaced1" if through - model_clients.WINDOW < model_encoding.SWITCH else "Compact1"
                    if (not late and actor == client and height >= lost and recipe == expected
                            and facts[4][:1] == ["Model"] and signal[:-1] == [
                                "AnswerModel", facts[4][1], event, step, [store[1], recipe], start, ["Wants", "open_tasks"]]
                            and signal[-1] in model_body.reports(start)):
                        copy = [deploy, height, signal[-1]]
                        return "LateAnswer", [facts, store, [*job[:-1], copy], *state[3:]], ["Quiet"], copy
                    return "Ignored", state, ["Quiet"], []
                # The original NoReply table can still answer reads and
                # recall a decision. No other signal can change the hold.
                if (signal == ["ModelClaim", step] and actor == "runner"
                        and index[1] == [step, start] and index[0] not in state[5]):
                    return None  # The private read waits without taking either store.
                previous = [facts, store, job[:7], *state[3:]]
                result = super().transition(previous, actor, signal, deploy, run=run, height=height, preferred=preferred)
                if result is None:
                    return None
                kind, after, effect, details = result
                require(after == previous, "unexpected change to held job")
                if kind == "ModelClaim" and len(signal) == 2:
                    view = details[1]
                    matched = view and matches_hold(state, signal[1])
                    details = [deploy, ["Held", writer, lost, view, late] if matched else []]
                return kind, state, effect, details
        result = super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if result is None or result[0] != "ModelReported" or signal[-1] != ["NoReply"]:
            return result
        kind, after, effect, details = result
        assignment = [job[4][0], job[3], job[5]]
        return kind, [*after[:2], [*after[2], assignment, []], *after[3:]], effect, details


def matches_hold(state, step):
    """Check the private linked slot independently of the flattened runner reply."""
    _, _, job, _, (count, head, deliveries, debit), slots, *_ = state
    match slots.get(count):
        case [key, _, ["ModelReport", [[_, through, [client, start, _], recipe], _,
              ["AwaitAnswer", _, ["Context", _, ["Question", event, ask], _]]], report, at], [["NoReply"], spent]]:
            expected = ["Reported", event, ask, start, report, at, ["NoReply"], [client, through, recipe]]
            return (step == ask and key == head == [step, start] and spent == debit
                    and model_allowance.live_delivery(deliveries, step) == [] and job[:-1] == expected)
    return False


def recorded(receipt, run, read, step):
    """Identify the writer of the immutable outcome and any later evidence."""
    match receipt:
        case {"details": [ref, ["Held", reported, lost, ["Recorded", observed, _, _,
              [_, ["ModelReport", [fields, base, ["AwaitAnswer", _, context]], _, _], [], _]] as view, late]]}:
            current = model_claim.recover(dict(receipt, details=[ref, view]), run, read, step)
            require(current["status"] == "NoReply" and type(lost) is int
                    and current["report"] == [reported, lost, ["NoReply"]], "wrong held report")
            match late:
                case []:
                    writer, body = None, None
                case [str(writer), at, body] if writer and type(at) is int:
                    require(lost <= at <= observed and body in model_body.reports(current["key"][1]),
                            "invalid late answer")
                case _:
                    raise ValueError("malformed late answer")
        case {"details": [_, ["Recorded", _, _, _, [_, ["ModelNote", fields, base, context, _, _, _],
                                                     [], [body, _]]]]}:
            current = model_claim.recover(receipt, run, read, step)
            writer = current["note"]
        case _:
            raise ValueError("need a held report or a Note before delivery")
    return current, fields, base, context, writer, body


def recover(run, uri, buffer, original, reply, latest, provider, destination, outage):
    """Read the settled outcome before delivery, without the saved copy or either verdict."""
    match latest, provider, destination, outage:
        case ({"read": read, "target": key,
               "result": result, "inclusions": dict() as later},
              [exchange, *extra], [first, [taken, accepted] as second],
              {"stopped": stop, "restored": back, "observations": dict() as seen}):
            match key:
                case [str(step), str(start)] if step and start and step != start:
                    target = step
                case []:
                    target = []
                case _:
                    raise ValueError("missing fresh Step or Start")
        case _:
            raise ValueError("need a claim lookup, earlier exchange and both deliveries")
    prior, earlier, pause = model_fresh_reply.check_prefix(
        run, uri, buffer, original, reply, exchange, first, second, outage, read, later)
    receipt = model_delivery_status.observation(result, run, uri, read, target, "ModelClaim")
    if target == []:
        # The verified runner term omitted the Step. Only the live first
        # hold on ReleaseRefusal can supply the missing key.
        match receipt:
            case {"details": [_, ["Held", _, _, ["Recorded", _, _, _,
                  [str(step), _, [], [_, [_, 1, 2, [_, str(start)], []]]]], _]]}:
                key = [step, start]
            case _:
                raise ValueError("missing first hold")
    current, fields, base, context, answer, body = recorded(receipt, run, read, step)
    require(current["key"] == key and current["spent"] == 1 and current["earlier"] == prior["targets"][1],
            "unrelated fresh outcome")
    commands, refs = model_fresh_reply.check_question(
        prior, earlier, pause, accepted, current, step, fields, base, context)
    client = current["client"]
    if current["status"] == "NoReply":
        commands.append((current["writer"], client, ["ReportModel", *refs, start, ["NoReply"]]))
    if answer:
        commands.append((answer, client, ["AnswerModel", *refs, start, ["Wants", "open_tasks"], body]))
    writers, timing = model_fresh_reply.check_writers(run, uri, original, reply, prior, later, commands, outage)
    observed, reports = model_fresh_claim.check_exchange(
        run, current, extra, taken, seen, stop, back, answer=answer)
    require(body is None or body in reports, "different fresh response bytes")
    return dict(prior=prior, pause=pause, key=key, event=current["event"], client=client,
                writers=writers, timing=timing, spent=current["spent"], status=current["status"],
                writer=current["writer"], answer=answer, response=model_body.response_bytes(body).hex() if body else None,
                value=current.get("value"), **observed)


if __name__ == "__main__":
    if sys.argv[1:] == ["--render"]:
        print(FreshOutcome("clientA", 1019).install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
    else:
        print(json.dumps(recover(**json.load(sys.stdin))))
