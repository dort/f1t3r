"""An owner release ends the MM2 hold. Only an unspent unit funds another Start."""
from pathlib import Path

from . import model_allowance, model_body, model_clients, model_delayed_answer
from .probe import require


def routes(source, valid, limit, *, first=False):
    """Use the assignment at closure, even after another repair or Ask."""
    extra = Path(__file__).with_suffix(".rho").read_text()
    if first:
        # FreshOutcome kept the client, window and recipe on the job.
        # The original Start is bound by the decision and the map key.
        assignment, same = "[client, through, recipe]", "signal.nth(5) == start"
        valid = valid.replace("winner", "start")
        late = "[identity, height, signal.nth(7)]"
    else:
        assignment, same = "[_, through, [client, winner, _], recipe]", "winner == start"
        late = "[identity, height, actor, signal]"
    extra = extra.replace("ASSIGNMENT", assignment).replace("SAME_START", same).replace("LATE_RETURN", late)
    extra = extra.replace("VALID_ANSWER", valid.replace("store.nth(1)", "repair"))
    extra = extra.replace("SPENT", "1" if first else "2").replace("PRIOR", "[]" if first else "_")
    extra = extra.replace("LIMIT", str(limit))
    require(source.count("  contract govern(") == source.count("modelStep, reserveModel,") == 1,
            "unexpected allowance routes")
    source = source.replace("  contract govern(", "  contract liveStep(")
    source = source.replace("modelStep, reserveModel,", "modelStep, liveStep, wakeStep, reserveModel,")
    route = '      ["Released" ...rest] => wakeStep!(actor, signal, identity, facts, store, job, height, *out)\n'
    return source, extra, route


class Reopen(model_delayed_answer.DelayedAnswer):
    def disposition(self, source, layer, valid):
        source, extra, route = routes(source, valid, self.controller.limit)

        # Replace the old job-local late slot with the indexed one above.
        begin = layer.index('        } else {\n          match job {\n            ["ModelClosed"')
        end = layer.index('\n      }\n      _ => decline!', begin)
        layer = layer[:begin] + "        } else { decline!(facts, store, job, *out) }" + layer[end:]
        for old, new in (
            ('["Superseded", [identity, height, signal], []]', '["Superseded", [identity, height, signal], [], assignment]'),
            ('"Superseded", facts, store, ["ModelClosed", pending, [identity, height, signal], []]',
             '''"Superseded", ["State", ["Turn", ["Rest"]], facts.nth(2), facts.nth(3), ["Ready"]],
                           store, ["Released", input, ask, start, report, identity]'''),
            ('["Superseded", decision, late] =>', '["Superseded", decision, late, _] =>'),
        ):
            require(layer.count(old) == 1, f"unexpected resolution near {old}")
            layer = layer.replace(old, new)
        return source, layer.replace("PEER", self.peer) + "\n" + extra, route

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        facts, store, job, decisions, index, slots = state
        count, head, evidence, budget = index
        ignored = "Ignored", state, ["Quiet"], []
        original = super().transition

        def step(current, command):
            return original(current, actor, command, deploy, run=run, height=height, preferred=preferred)

        def save(live, start, resolution):
            updated = [count, head, {**evidence, start: resolution}, budget]
            return [*live, updated, slots]

        match signal:
            case ["AnswerModel", _, _, _, _, str(start), _, _] if start in evidence:
                match evidence[start]:
                    case ["Superseded", [_, closed, command] as decision, [], assignment]:
                        _, n, event, ask, repair, winner, _, _ = command
                        _, _, (client, ref, _), recipe = assignment
                        if (actor == client and start == winner == ref and height >= closed and
                                signal[:-1] == ["AnswerModel", n, event, ask, [repair, recipe], start,
                                               ["Wants", "open_tasks"]] and signal[-1] in model_body.reports(start)):
                            late = [deploy, height, actor, signal]
                            after = save(state[:4], start, ["Superseded", decision, late, assignment])
                            return "LateAnswer", after, ["Quiet"], late
                return ignored

        if job[:1] == ["Released"]:
            _, event, ask, start, writer, owner = job
            if actor == "agent" and signal == ["ResumeModel", *job[1:]]:
                match evidence.get(start), budget:
                    case ["Superseded", [decision, at, cmd], _, _], [input_id, 2, cap, grant, _]:
                        if (owner == decision and height >= at and input_id == event and head == grant == [ask, start]
                                and cap == self.controller.limit > 2 and facts[1] == ["Turn", ["Rest"]]
                                and facts[4] == ["Ready"] and facts[2] == ["At", ["Next", cmd[1]]]
                                and cmd == ["SupersedeModel", cmd[1], event, ask, store[1], start, writer, "owner"]):
                            awake = ["State", ["Turn", ["Think"]], *facts[2:]]
                            return step([awake, store, ["Request", event], decisions, index, slots], ["Step"])
            recall = (actor == "owner" and len(signal) == 4 and signal[0] == "Decide"
                      and isinstance(signal[1], str) and signal[1] in decisions)
            if not (recall or signal in (["QueryAttempt"], ["Inspect"], ["Refresh"])
                    or signal[:1] in (["Decision"], ["ModelTranscript"], ["ModelHistory"])):
                return ignored

        kind, after, effect, details = step(state, signal)
        if kind == "Superseded":
            _, event, ask, start, writer, _, _ = job
            rest = ["State", ["Turn", ["Rest"]], *facts[2:4], ["Ready"]]
            released = ["Released", event, ask, start, writer, deploy]
            assignment = slots[count][2][1][0]
            after = save([rest, store, released, decisions], start, ["Superseded", details, [], assignment])
        return kind, after, effect, details


class Funded(Reopen):
    """Three units at installation. No refill command."""
    controller = model_allowance.Allowance(3)


if __name__ == "__main__":
    print(Funded("clientA", 1019).install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
